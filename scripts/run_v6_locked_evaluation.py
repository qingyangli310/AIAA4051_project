"""Run frozen v9/v9/v6 CUDA pipeline without changing checkpoints or decoding."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage', choices=['smoke', 'dev', 'id', 'ood', 'generation'], required=True)
    args = p.parse_args()
    cfg = ROOT/'configs/pipeline_v6_posthoc_locked.json'
    config = json.loads(cfg.read_text())
    models = config['task_models']
    base = '/data/liqingyang/hf_cache_project6/hub/models--google--flan-t5-base/snapshots/7bcac572ce56db69c1ea7c8af255c5d7c9672fc2'
    baseline = '/data/liqingyang/project6_repair_v4_20261126/results/flan_repair_v4_no_feedback/checkpoint-final'
    stage = args.stage
    data = ('artifacts/generation_trace_v9/data/transformed_dev.jsonl'
            if stage in ('smoke', 'dev') else
            'data/part1/generation_id_test.jsonl' if stage == 'generation' else
            f'data/part1/repair_{stage}_test.jsonl')
    cmd = [sys.executable, str(ROOT/'scripts/run_full_pipeline.py'),
        '--data', data, '--output', f'results/pipeline_v6_live_{stage}',
        '--split', 'dev' if stage in ('smoke', 'dev') else 'test',
        '--generator-checkpoint', models['generation']['checkpoint'],
        '--verifier-mode', 'text_v9', '--verifier-base-checkpoint', base,
        '--verifier-checkpoint', models['verification']['checkpoint'],
        '--repair-checkpoint', models['repair']['checkpoint'],
        '--repair-output-format', 'trace_only', '--repair-prompt-protocol', 'resume_trace_v1',
        '--repair-num-beams', '4', '--no-feedback-repair-checkpoint', baseline,
        '--no-feedback-repair-output-format', 'trace_only',
        '--no-feedback-repair-prompt-protocol', 'feedback_localized_v1',
        '--conditions', 'direct', 'self_feedback', 'executor_feedback', 'no_feedback']
    if stage == 'smoke':
        cmd += ['--limit', '3']
    if stage in ('id', 'ood', 'generation'):
        cmd += ['--confirm-frozen-test', '--posthoc-test', '--protocol-config', str(cfg)]
    if stage in ('id', 'ood'):
        cmd += ['--candidate-source', 'dataset', '--candidate-condition',
                'id_single_error' if stage == 'id' else 'ood_double_error']
    subprocess.run(cmd, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
