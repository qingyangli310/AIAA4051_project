# Project 6 Member B 交接

最终 Pipeline 为 Generator v9 + Text Verifier v9 + Repair v6（Executor-feedback）。B 提供前两段的 checkpoint、训练依据和实跑记录。模型路径、数据哈希和解码设置以 [V6 锁定配置](../../configs/pipeline_v6_posthoc_locked.json) 为准。

## 权重和校验

- [Generator v9 `checkpoint-final`](../../artifacts/generation_trace_v9/checkpoint-final)，HPC 作业 `853633`，Dev 选定第 3 轮，输出为 `trace_only`，greedy 解码，最多生成 128 个 token。
- [Text Verifier v9 坐标判断](../../external/flan-t5-base)，原始 `google/flan-t5-base`，revision `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`，固定阈值 `-0.2637810707092285`。[上游快照](https://huggingface.co/google/flan-t5-base/tree/7bcac572ce56db69c1ea7c8af255c5d7c9672fc2) · [Apache 2.0 许可](../../external/flan-t5-base/LICENSE)
- [Text Verifier v9 动作判断](../../artifacts/verifier_v7/checkpoint-best)，HPC 作业 `909760`，选定第 2 轮，同时加载 `model.safetensors` 与 `step_head.safetensors`。Text Verifier v9 组合这两条判断路径。

克隆到能访问此 GitHub 仓库的环境后，在仓库根目录获取权重并校验。`SHA256SUMS` 也用于校验随附的四份原始日志。

```bash
git lfs pull --include="artifacts/generation_trace_v9/checkpoint-final/model.safetensors,artifacts/verifier_v7/checkpoint-best/*.safetensors,external/flan-t5-base/model.safetensors" --exclude=""
sha256sum -c docs/member_b_v9_handoff/SHA256SUMS
```

## 训练记录

两次训练报告均记录 NVIDIA H100 80GB HBM3、PyTorch `2.9.1+cu128`、Transformers `4.57.6`、BF16 和 seed 42。GPU 驱动和 Python 版本以原作业记录为准。

- Generator 训练了 3 轮、750 步，使用 Train2000 和 Dev100。[训练报告](../../results/generation_trace_v9/run_report.json) · [结构化训练日志](../../results/generation_trace_v9/train_log.json) · [Slurm 输出](logs/gen_trace_853633.out) · [Slurm stderr](logs/gen_trace_853633.err)
- Verifier 动作模型使用 Train1000 和 Dev50，总共训练 3 轮，第 2 轮入选。训练与 Dev 的数据 SHA-256 与 Slurm 输出一致。[训练报告](../../results/generator_v9_verifier_text_v9_dev100/movement_training_report.json) · [Slurm 输出](logs/verify_text_909760.out) · [Slurm stderr（空文件）](logs/verify_text_909760.err)

### TextVerifierV9 训练复现缺项

作业 `909760` 实际读取的以下原件尚未在仓库历史、现有远端分支或本次交接包中找到，因此当前只能核验训练报告和作业日志，不能从仓库完整重建 `obstacle_pairs_v5` 训练集：

- Train1000 `verification_train.jsonl`，预期 SHA-256 为 `5342ace986f44a589e518cd8893febb82b1050e3fb7fc9ab1e4e29b5ec4e1bfd`；
- Dev50 `verification_dev.jsonl`，预期 SHA-256 为 `24bdb1f3f4b26849aea5fa61313c3f07774471f09ce22154d9d43165ed45d07e`；
- `obstacle_pairs_v5` 的原始构建脚本；
- 150 对样本的 ID 映射（训练报告记录其中 110 对来自 `v9_train_mined`、40 对来自 `controlled_counterexample`）。

找到原件后必须先逐项核验上述数据哈希及训练报告中的 150 对统计，再按团队的数据发布规则接入。不要用仓库内历史 A 版 Verification、`verification_trace_v1` 或其他同名 JSONL 替代；若内容包含受保护样本，应继续留在授权存储，只在仓库记录受控位置、清单和哈希。

## Flan-T5-base 选型

历史架构对照把 Flan-T5 设为 base 规格，以便和普通 T5-base 做同规模档位的比较。原 Train2000 / Dev20 对照记录为 Flan-T5-base `7/20`。同设置下普通 T5-base 和 T5-small 的实跑报告未找到，因此可核验的架构对照记录限于该 Flan 结果。最终 Generator v9 从锁定的 Flan-T5-base 快照初始化，使用 Dev 选出的第 3 轮 checkpoint。它在另一套 Dev100 上的本地路径诊断为 `66/100`。[Generator v9 归档](../../artifacts/generation_trace_v9/README.md) · [Flan-T5-base 快照清单](../../external/flan-t5-base/model_manifest.json)

## 真实权重运行检查

本地 CPU 使用 PyTorch `2.6.0+cpu` 和 Transformers `4.57.6`，对 3 条固定 Dev 样本真实运行 Generator → Verifier。3 条 Generator 输出均可解析，Verifier 放行 2 条合法路径并拦下第 2 步撞障碍的候选。3 条 Generator 和 Verifier 输出与归档一致。该记录覆盖 B 的两段模型。三段联调由团队接入 Repair v6 后单独留档。[运行报告](dev_smoke/report.json) · [逐条记录](dev_smoke/records.jsonl) · [运行指南](../VERIFIER_TEXT_V9_RUNBOOK.md)

锁定的 ID/OOD 结果属于 `posthoc_exposed_test`。本次交接的真实权重检查使用 Dev 样本。[V6 评估记录](../../results/REPAIR_V6_FULL_TEST.md)
