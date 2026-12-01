"""Reformat the fixed v4 Train/Dev candidates as resume-state Trace tasks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.part1.data import read_jsonl, write_jsonl
from src.repair.resume import resume_request
from scripts.build_generation_like_repair_data import shortest_suffix, trace_target
from src.executor.executor import execute_plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    manifest = {'protocol': 'resume_trace_v1', 'seed': 42, 'splits': {}}
    environments = {}
    for split in ('train', 'dev'):
        source = ROOT / f'data/repair_feedback_localized_v4/executor_feedback/repair_{split}.jsonl'
        rows, terminal = [], 0
        originals = read_jsonl(source)
        environments[split] = {r['environment_id'] for r in originals}
        for row in originals:
            grid, prefix, prompt = resume_request(row['grid'], row['candidate_plan'], row['executor_label'])
            suffix = shortest_suffix(grid, grid['start'])
            if not suffix:
                terminal += 1  # Runtime handles already-at-goal without inference.
                continue
            assert execute_plan(row['grid'], prefix + suffix)['success']
            rows.append({**row, 'original_grid': row['grid'], 'grid': grid,
                         'valid_prefix': prefix, 'target_plan': suffix,
                         'input_text': prompt, 'target_text': trace_target(grid, suffix),
                         'prompt_protocol': 'resume_trace_v1', 'output_format': 'trace_only'})
        output = args.output / f'repair_{split}.jsonl'
        write_jsonl(output, rows)
        manifest['splits'][split] = dict(rows=len(rows), terminal_without_model=terminal,
            source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    assert not environments['train'] & environments['dev']
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
