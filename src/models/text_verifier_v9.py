"""Pure-text Flan-T5 verifier with Dev-calibrated coordinate comparisons."""

from __future__ import annotations

import hashlib
from pathlib import Path

import torch
from torch import nn
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, T5EncoderModel

from src.executor.executor import ACTION_DELTAS
from src.models.output_parser import parse_verification
from src.models.prompts import validate_grid

BASE_FLAN_SHA = "1dfb70afdcedceb9f9fae2f9b68e004ad934361fb35b9b2bd50b45ea90790fc8"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


TAGS = ('ok', 'obstacle_collision', 'out_of_bounds', 'invalid_action_token', 'goal_not_reached')
IGNORE = -100


def trace_lines(grid, plan):
    position = tuple(grid['start'])
    lines = []
    for i, action in enumerate(plan):
        delta = ACTION_DELTAS.get(action.strip().lower())
        if position is None or delta is None:
            position = None
        else:
            position = (position[0] + delta[0], position[1] + delta[1])
        cell = str(position) if position is not None else '?'
        lines.append(f'Step {i}: {action} -> {cell}. Check:')
    lines.append(f'End after {len(plan)} actions at {position if position is not None else "?"}. Goal check:')
    return lines


def encode(tokenizer, grid, plan):
    """Encode the map, coordinate trace and checking instructions as text."""
    validate_grid(grid)
    obstacles = ', '.join(str(tuple(cell)) for cell in sorted(grid['obstacles'])) or 'none'
    prompt = (
        f"Grid: {grid['rows']} rows, {grid['cols']} columns. Coordinates: (row, column), zero-based.\n"
        f"Start: {tuple(grid['start'])}. Goal: {tuple(grid['goal'])}. Obstacles: {obstacles}.\n"
        "Check each action. An unknown action is invalid_action_token. A destination outside "
        "the grid is out_of_bounds. A destination listed in Obstacles is obstacle_collision. "
        "Use ok for a legal move. If all moves pass, check whether the last position equals "
        "Goal; use goal_not_reached otherwise.\n"
    )
    ids = tokenizer.encode(prompt, add_special_tokens=False)
    positions = []
    for line in trace_lines(grid, plan):
        ids.extend(tokenizer.encode(line, add_special_tokens=False))
        positions.append(len(ids) - 1)
    ids.append(tokenizer.eos_token_id)
    if len(ids) > 512:
        raise ValueError(f'Input exceeds 512 tokens: {len(ids)}')
    return ids, positions


def collate(features, pad):
    max_tokens = max(len(x[0]) for x in features)
    max_steps = max(len(x[1]) for x in features)
    ids, attention, positions, terminal, labels = [], [], [], [], []
    for tokens, checks, targets in features:
        n, k = len(tokens), len(checks)
        ids.append(tokens + [pad] * (max_tokens-n))
        attention.append([1]*n + [0]*(max_tokens-n))
        positions.append(checks + [0]*(max_steps-k))
        terminal.append([False]*(k-1) + [True] + [False]*(max_steps-k))
        labels.append(targets + [IGNORE]*(max_steps-k))
    return tuple(torch.tensor(x) for x in (ids, attention, positions, terminal, labels))


class StepVerifier(nn.Module):
    def __init__(self, encoder):
        super().__init__()
        self.encoder = encoder
        self.head = nn.Linear(encoder.config.d_model, len(TAGS))

    def forward(self, ids, attention, positions, terminal):
        hidden = self.encoder(input_ids=ids, attention_mask=attention).last_hidden_state
        batch = torch.arange(len(ids), device=ids.device)[:, None]
        logits = self.head(hidden[batch, positions]).float()
        # Legal output vocabulary depends only on whether this is an action or the end.
        classes = torch.arange(len(TAGS), device=ids.device)
        forbidden = (terminal.unsqueeze(-1) & (classes > 0) & (classes < 4)) | (~terminal.unsqueeze(-1) & (classes == 4))
        return logits.masked_fill(forbidden, -1e9)

    @classmethod
    def load(cls, path):
        from safetensors.torch import load_file
        model = cls(T5EncoderModel.from_pretrained(path, local_files_only=True))
        model.head.load_state_dict(load_file(str(path/'step_head.safetensors')))
        return model


def landings(grid, plan):
    position = tuple(grid['start'])
    positions = []
    for action in plan:
        delta = ACTION_DELTAS.get(action.strip().lower())
        if position is None or delta is None:
            position = None
        else:
            position = (position[0] + delta[0], position[1] + delta[1])
        positions.append(position)
    return positions


@torch.inference_mode()
def coordinate_scores(model, tokenizer, pairs):
    yes = tokenizer.encode('yes', add_special_tokens=False)
    no = tokenizer.encode('no', add_special_tokens=False)
    if len(yes) != 1 or len(no) != 1:
        raise ValueError('Expected single-token answers with Flan-T5 tokenizer')
    scores = {}
    ordered = sorted(pairs)
    for start in range(0, len(ordered), 24):
        batch = ordered[start:start+24]
        text = [f'Are coordinates {a} and {b} exactly the same? Answer yes or no.' for a, b in batch]
        x = tokenizer(text, padding=True, return_tensors='pt').to(model.device)
        begin = torch.full((len(batch), 1), model.config.decoder_start_token_id, device=model.device)
        logits = model(**x, decoder_input_ids=begin).logits[:, 0]
        margins = (logits[:, yes[0]] - logits[:, no[0]]).tolist()
        scores.update(zip(batch, margins))
    return scores


# Previously selected on the collision subset of Hard Dev. Kept fixed here.
COORDINATE_THRESHOLD = -0.2637810707092285
MOVEMENT_ERRORS = {'invalid_action_token', 'out_of_bounds'}


def trace_checks(grid, plan, tags):
    coords = landings(grid, plan)
    stop = next((i for i, tag in enumerate(tags) if tag in MOVEMENT_ERRORS or coords[i] is None), len(plan))
    goal_pair = None
    if stop == len(plan):
        final = coords[-1] if coords else tuple(grid['start'])
        goal_pair = tuple(grid['goal']), final
    pairs = [tuple((tuple(obstacle), coord) for obstacle in grid['obstacles']) for coord in coords[:stop]]
    return pairs, goal_pair, stop


def combine(grid, plan, tags, coordinate_cache):
    pairs, goal_pair, stop = trace_checks(grid, plan, tags)
    reason, step = None, None
    for i, check in enumerate(pairs):
        if any(coordinate_cache[pair] > COORDINATE_THRESHOLD for pair in check):
            reason, step = 'obstacle_collision', i
            break
    else:
        if stop < len(plan):
            if tags[stop] not in MOVEMENT_ERRORS:
                return 'unresolved', {'reason': 'movement_unresolved', 'step': stop}
            reason, step = tags[stop], stop
        elif coordinate_cache[goal_pair] <= COORDINATE_THRESHOLD:
            reason, step = 'goal_not_reached', len(plan)

    output = 'valid' if reason is None else f'invalid | step={step} | reason={reason}'
    return output, {
        'movement_tags': tags,
        'max_obstacle_margins': [max((coordinate_cache[p] for p in check), default=None) for check in pairs],
        'goal_margin': coordinate_cache[goal_pair] if goal_pair is not None else None,
    }


class TextVerifierV9:
    def __init__(self, base, movement, device='cuda'):
        if digest(base / 'model.safetensors') != BASE_FLAN_SHA:
            raise ValueError('Coordinate matcher requires the original Flan-T5-base used by the Dev probe')
        self.base_tok = AutoTokenizer.from_pretrained(base, local_files_only=True)
        self.base = AutoModelForSeq2SeqLM.from_pretrained(base, local_files_only=True).to(device).eval()
        self.move_tok = AutoTokenizer.from_pretrained(movement, local_files_only=True)
        self.move = StepVerifier.load(movement).to(device).eval()
        self.device = device
        self.cache = {}

    @torch.inference_mode()
    def movement_tags(self, cases):
        encoded = []
        for grid, plan in cases:
            ids, positions = encode(self.move_tok, grid, plan)
            encoded.append((ids, positions, [IGNORE]*len(positions)))
        answers = []
        for start in range(0, len(cases), 8):
            batch = encoded[start:start+8]
            ids, att, pos, end, _ = collate(batch, self.move_tok.pad_token_id)
            picks = self.move(*(x.to(self.device) for x in (ids, att, pos, end))).argmax(-1).tolist()
            for row, (_, positions, _) in zip(picks, batch):
                answers.append([TAGS[j] for j in row[:len(positions)-1]])
        return answers

    def verify_many(self, cases):
        tags_by_case = self.movement_tags(cases)
        pairs_needed = set()
        for (grid, plan), tags in zip(cases, tags_by_case, strict=True):
            groups, goal_pair, _ = trace_checks(grid, plan, tags)
            pairs_needed.update(pair for group in groups for pair in group)
            if goal_pair is not None:
                pairs_needed.add(goal_pair)
        missing = pairs_needed - self.cache.keys()
        if missing:
            self.cache.update(coordinate_scores(self.base, self.base_tok, missing))
        results = []
        for (grid, plan), tags in zip(cases, tags_by_case, strict=True):
            raw, trace = combine(grid, plan, tags, self.cache)
            results.append({**parse_verification(raw, len(plan)), 'trace': trace})
        return results

    def verify(self, grid, plan):
        return self.verify_many([(grid, plan)])[0]
