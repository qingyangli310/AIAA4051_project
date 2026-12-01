"""Repair from a verifier-selected state using the Generator v9 Trace contract."""
from copy import deepcopy

from generation_trace_v9.state_format import build_trace_prompt
from src.models.output_parser import parse_trace
from src.models.prompts import _position_after_prefix, validate_grid


def resume_request(grid, candidate, feedback):
    validate_grid(grid)
    if not isinstance(feedback, dict):
        raise ValueError('resume_trace_v1 requires verifier feedback')
    step = feedback.get('first_error_step')
    if type(step) is not int or not 0 <= step <= len(candidate):
        raise ValueError('invalid feedback step')
    resumed = deepcopy(grid)
    resumed['start'] = _position_after_prefix(grid, candidate, step)
    # Bad model feedback can imply an impossible resume state. Do not silently
    # substitute executor ground truth in the self-feedback branch.
    validate_grid(resumed)
    prompt = build_trace_prompt(resumed)
    return resumed, candidate[:step], prompt


def repair_resume(infer, grid, candidate, feedback, max_tokens):
    resumed, prefix, prompt = resume_request(grid, candidate, feedback)
    if resumed['start'] == resumed['goal']:
        return dict(raw_output='', repaired_plan=prefix, parse_success=True,
                    prompt=prompt, resume_position=resumed['start'], already_at_goal=True)
    options = (infer.repair_candidates(prompt, max_tokens)
               if getattr(infer, 'repair_num_beams', 1) > 1 else [infer(prompt, max_tokens)])
    raw = options[0]
    constrained = getattr(infer, 'repair_num_beams', 1) > 1
    selected = False
    step = feedback['first_error_step']
    blocked = (candidate[step] if step < len(candidate) and feedback.get('reason')
               in ('obstacle_collision', 'out_of_bounds') else None)
    for option in options:
        parsed_option = parse_trace(option, resumed)
        if parsed_option['parse_success'] and (blocked is None or
                (parsed_option['plan'] and parsed_option['plan'][0] != blocked)):
            raw = option
            selected = True
            break
    if constrained and not selected:
        return dict(raw_output=raw, repaired_plan=[], parse_success=False,
                    prompt=prompt, resume_position=resumed['start'], valid_prefix=prefix,
                    decoding_candidates=options, constraint_exhausted=True)
    parsed = parse_trace(raw, resumed)
    return dict(raw_output=raw,
                repaired_plan=prefix + parsed['plan'] if parsed['parse_success'] else [],
                parse_success=parsed['parse_success'], prompt=prompt,
                resume_position=resumed['start'], valid_prefix=prefix,
                decoding_candidates=options,
                trace_positions=parsed.get('trace_positions'))
