"""CUDA Repair evaluation on archived frozen Generator v9 / TextVerifierV9 outputs."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.part1.data import read_jsonl, write_jsonl
from src.repair.resume import repair_resume
from src.executor.executor import execute_plan
from src.pipeline import executor_feedback


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--device', default='cuda:0')
    p.add_argument('--beams', type=int, default=1)
    p.add_argument('--avoid-known-error', action='store_true')
    p.add_argument('--include-shuffled-feedback', action='store_true')
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    tokenizer = AutoTokenizer.from_pretrained(args.checkpoint, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(args.checkpoint, local_files_only=True,
                                                dtype=torch.bfloat16).to(args.device).eval()
    blocked_action = None
    decoding_candidates = []
    def infer(prompt, limit):
        x = tokenizer(prompt, return_tensors='pt', truncation=False).to(args.device)
        with torch.inference_mode():
            y = model.generate(**x, do_sample=False, num_beams=args.beams,
                               num_return_sequences=args.beams, max_new_tokens=limit)
        outputs = tokenizer.batch_decode(y, skip_special_tokens=True)
        decoding_candidates.extend(outputs)
        for raw in outputs:
            actions = re.findall(r'\b(up|down|left|right)\b', raw)
            if blocked_action is None or (actions and actions[0] != blocked_action):
                return raw
        return outputs[0]
    class Infer:
        repair_num_beams = args.beams if args.avoid_known_error else 1
        def repair_candidates(self, prompt, limit):
            infer(prompt, limit)
            return list(decoding_candidates)
        def __call__(self, prompt, limit):
            # Pure beam ablation returns the highest-scoring output.
            infer(prompt, limit)
            return decoding_candidates[0]
    runner = Infer()
    archive = ROOT / 'results/generator_v9_verifier_text_v9_dev100/records.jsonl'
    results = []
    archive_rows = read_jsonl(archive)
    conditions = ['self_feedback', 'executor_feedback']
    if args.include_shuffled_feedback:
        conditions.append('shuffled_executor_feedback')
    groups = {}
    for row in archive_rows:
        if not row['executor_label']['success']:
            groups.setdefault(len(row['candidate_plan']), []).append(row)
    donors = {}
    for group in groups.values():
        for index, target in enumerate(group):
            key = lambda r: (r['executor_label']['first_error_step'], r['executor_label']['reason'])
            candidates = group[index+1:] + group[:index+1]
            donors[target['base_sample_id']] = next((r for r in candidates if key(r) != key(target)), candidates[0])
    for row in archive_rows:
        grid, candidate = row['grid'], row['candidate_plan']
        original = execute_plan(grid, candidate)
        for condition in conditions:
            feedback = row['verification'] if condition == 'self_feedback' else executor_feedback(original)
            changed = False
            if condition == 'shuffled_executor_feedback' and not original['success']:
                donor = donors[row['base_sample_id']]
                feedback = executor_feedback(donor['executor_label'])
                changed = (feedback['first_error_step'], feedback['reason']) != (original['first_error_step'], original['reason'])
            decoding_candidates = []
            step = feedback.get('first_error_step')
            blocked_action = (candidate[step] if args.avoid_known_error
                and feedback.get('reason') in ('obstacle_collision', 'out_of_bounds')
                and type(step) is int and 0 <= step < len(candidate) else None)
            repair = None
            error = None
            try:
                if feedback.get('valid') is False and feedback.get('parse_success') is not False:
                    repair = repair_resume(runner, grid, candidate, feedback, 128)
                plan = candidate if repair is None else repair['repaired_plan']
            except ValueError as exc:
                # A bad model-selected resume state is logged, never corrected
                # using hidden executor labels.
                error = str(exc)
                plan = candidate
            final = execute_plan(grid, plan)
            results.append(dict(base_sample_id=row['base_sample_id'], condition=condition,
                grid=grid, candidate_plan=candidate, candidate_executor=original,
                verification=feedback, repair=repair, repaired_plan=plan,
                final_result=final, error=error, decoding_candidates=decoding_candidates,
                feedback_content_changed=changed))
    summary = {}
    for condition in conditions:
        rows = [r for r in results if r['condition'] == condition]
        summary[condition] = dict(examples=len(rows),
            success=sum(r['final_result']['success'] for r in rows),
            recovered=sum(not r['candidate_executor']['success'] and r['final_result']['success'] for r in rows),
            regressed=sum(r['candidate_executor']['success'] and not r['final_result']['success'] for r in rows),
            repair_attempts=sum(r['repair'] is not None for r in rows),
            errors=sum(r['error'] is not None for r in rows),
            feedback_content_changed=sum(r['feedback_content_changed'] for r in rows))
    args.output.mkdir(parents=True)
    write_jsonl(args.output/'records.jsonl', results)
    report = dict(summary=summary, checkpoint=str(args.checkpoint),
        archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        upstream='Frozen archived Generator v9 and TextVerifierV9 outputs; only Repair is inferred live',
        protocol='resume_trace_v1', decoding=dict(num_beams=args.beams,
            avoid_known_error=args.avoid_known_error, do_sample=False))
    (args.output/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
