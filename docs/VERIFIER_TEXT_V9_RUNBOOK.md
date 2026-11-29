# 文本 Verifier v9 与 Generator v9 的 Dev 联调

这是独立的 **Dev 实验**。Generator v9 生成 Trace 并解析出动作，Verifier v9 接收实际候选和地图，输出 `valid` 或 `invalid | step=... | reason=...`。脚本用 canonical executor 事后评分，报告分别记录正确放行、错误放行、正确拦截和误拦。使用 Verifier v9 和 Repair v4 的三段 Dev 联调见下文，正式 ID/OOD 仍使用已锁定的配置。

## 模型与训练来源

- Generator v9 在 2,000 条训练样本上训练 3 轮，联调使用作业 853633 的最终 checkpoint。见 [训练报告](../results/generation_trace_v9/run_report.json)。
- Verifier 的越界和非法动作判断使用作业 909760 的 v7 Flan-T5 encoder 和逐步分类头。训练用 1,000 条记录、seed 42、3 轮，选第 2 轮。1,000 条中包含 150 对配对记录，并保留 125 条从 v9 输出挖掘的撞墙样本。训练数据包含自然候选和移动障碍的增强数据，这一结果应作为 Dev 探索报告。见 [v7 训练报告](../results/generator_v9_verifier_text_v9_dev100/movement_training_report.json)。
- 原始 Flan-T5-base revision 为 `7bcac572ce56db69c1ea7c8af255c5d7c9672fc2`。它逐对比较障碍坐标和落点，也比较终点坐标。程序使用模型的 `yes` 分数减去 `no` 分数，在困难 Dev 的 25 条合法与 15 条撞墙候选上选出阈值 `-0.2637810707092285`，然后固定阈值跑自然 Dev100。完整联调只进行推理。

源码提供 `TextVerifierV9.verify(grid, plan)`。它只从地图、动作和模型分数生成反馈。程序推算几何落点并取模型预测的第一处错误。

## 复算已归档结果

在仓库根目录运行。这条命令从 100 条已保存的输出重新解析并执行评分。

```bash
python scripts/run_generator_verifier_dev.py \
  --replay-archive \
  --output results/runs/generator_text_verifier_replay
```

## 重新运行两段推理

准备以下三个 checkpoint 目录。

- `GEN_CHECKPOINT` 指向 Generator v9 的 `checkpoint-final`。可使用本仓库的 [LFS 权重](../artifacts/generation_trace_v9/README.md)。
- `BASE_FLAN_CHECKPOINT` 指向项目原始 Flan-T5-base 本地快照。
- `V7_CHECKPOINT` 指向作业 909760 的 `outputs/text_v7_909760/model/checkpoint-best`，目录须包含 tokenizer、encoder 和 `step_head.safetensors`。从原作业持有人处取得该目录。各权重哈希记录在 [实际联调报告](../results/generator_v9_verifier_text_v9_dev100/joint_report.json)。

在已加载项目环境的 GPU 节点执行。可先用 `--limit 3` 检查接口。

```bash
python scripts/run_generator_verifier_dev.py \
  --generator "$GEN_CHECKPOINT" \
  --base-flan "$BASE_FLAN_CHECKPOINT" \
  --movement "$V7_CHECKPOINT" \
  --output results/runs/generator_text_verifier_live
```

归档结果为 100/100 Trace 可解析，Generator 产出 66 条合法路径。Verifier 放行其中 61 条，拦下全部 34 条撞墙路径，误拦 5 条合法路径。34 条撞墙中 32 条的首错步号和原因均正确，Macro-F1 为 0.946。见 [结果与逐条记录](../results/generator_v9_verifier_text_v9_dev100/README.md)。

## 与 Repair v4 联调

在仓库根目录沿用上面三个 checkpoint 变量。将 `REPAIR_V4_CHECKPOINT` 设为队友的反馈版 Repair v4 的 `checkpoint-final`。如果账号无法读取[锁定配置](../configs/final_pipeline_v4_locked.yaml)中的 Repair 路径，请队友提供可读的完整 checkpoint 目录。

在 GPU 节点先加 `--limit 3`，并使用单独的输出目录检查接口。然后运行完整 Dev100。

```bash
python scripts/run_full_pipeline.py \
  --split dev \
  --data artifacts/generation_trace_v9/data/transformed_dev.jsonl \
  --output results/runs/text_v9_repair_v4_dev100 \
  --generator-checkpoint "$GEN_CHECKPOINT" \
  --verifier-mode text_v9 \
  --verifier-base-checkpoint "$BASE_FLAN_CHECKPOINT" \
  --verifier-checkpoint "$V7_CHECKPOINT" \
  --repair-checkpoint "$REPAIR_V4_CHECKPOINT" \
  --generator-output-format trace_only \
  --repair-output-format trace_only \
  --repair-prompt-protocol feedback_localized_v1 \
  --conditions direct self_feedback executor_feedback
```

每个样本只生成一次。`direct` 直接评分，`self_feedback` 由语言模型判断是否修复并提供错误位置，`executor_feedback` 由执行器提供同样格式的反馈。两个反馈分支使用同一个 Repair v4，最终都由执行器评分。

在 `report.json` 中查看 `summary.conditions` 下每组的端到端成功数和 `path_outcomes`，比较送修数、修好的原始失败数，以及修坏的原始成功数。逐条的反馈、修复输出和最终执行结果在 `records.jsonl`。

HPC 实测完成 100/100 条，三组分别成功 66、75 和 78 条。模型反馈修好 11 条、修坏 2 条，净增 9 条。[实测结果与报告](../results/full_pipeline_dev_text_verifier_v9_repair_v4/README.md)
