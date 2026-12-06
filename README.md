# AIAA4051 Project 6 — Grid path planning with feedback

## Recommended post-hoc system (2026-12-06)

The repository's recommended current model lineup is Generator v9 + Text
Verifier v9 + Resume Trace Repair v6, with the canonical Executor as the final
acceptance check. Use the locked identity and hashes in
[`configs/pipeline_v6_posthoc_locked.json`](configs/pipeline_v6_posthoc_locked.json).
The V6 ID/OOD results are `posthoc_exposed_test`, not a new blind test. Keep
Direct, Self-feedback, Executor-feedback and the independently trained
no-feedback v4 condition separate; V4 remains the historical formal record,
and V5 remains Dev diagnostics. Do not combine V4/V6 statistics.

For current pipeline entry points and replay limits see
[`docs/REPAIR_V6_RUNBOOK.md`](docs/REPAIR_V6_RUNBOOK.md). For the unified
environment/install/test/data audit guide see
[`docs/PROJECT6_UNIFIED_GUIDE.md`](docs/PROJECT6_UNIFIED_GUIDE.md). Model
weight availability and SHA checks are indexed in
[`docs/MODEL_PROVENANCE.md`](docs/MODEL_PROVENANCE.md).

研究比较 **Direct Generation、Self-feedback 和 Executor-feedback**。在相同地图和初始候选路径上，观察反馈与 Repair 对最终成功率的影响。Generator 是对照实验的共同输入。模型选择使用 Dev，正式测试使用冻结的 ID/OOD 条件。

| 成员 | 模块 | 主要入口 |
|---|---|---|
| A | PPNL 读取、冻结划分、错误注入、确定性 Executor | `src/data/load_ppnl.py`、`src/executor/executor.py` |
| B | Generation、Verification、提示与解析 | `src/models/`、`src/part1/baselines.py`、`generation_trace_v9/` |
| C | Repair、管线与指标 | `src/repair/`、`src/pipeline.py`、`src/evaluation/metrics.py` |

- [项目结构、接口和运行指南](docs/PROJECT6_UNIFIED_GUIDE.md)
- [实验进度、结果与 checkpoint 索引](docs/PROJECT6_EXPERIMENT_INDEX.md)
- [2026-12-06 工程最终验收记录](docs/PROJECT6_ENGINEERING_FINAL_ACCEPTANCE.md)
- [分支整合报告](docs/PROJECT6_INTEGRATION_REPORT.md)
- [原团队协议](docs/Project6_团队统一协议.md)

## 快速验证

在仓库根目录运行。从学校 GPU 环境运行模型前，请按运行指南检查 Python、PyTorch 和 CUDA 版本。

```bash
uv run --python 3.12 --with pytest==8.4.2 --with pyyaml==6.0.3 python -m pytest -q
python scripts/demo_executor_and_leakage.py
```

统一的真实模型比较入口为 `scripts/run_full_pipeline.py`。它对每个网格只运行
一次 Generator，并让 Direct、Self-feedback、Executor-feedback 和可选的
no-feedback / shuffled-feedback 条件共享同一候选路径。正式 Test 运行必须提供
已锁定的 [`configs/final_pipeline_v4_locked.yaml`](configs/final_pipeline_v4_locked.yaml)。
正式 V4 ID/OOD 结果已归档且测试集已曝光；不要将再次运行称作盲测。V6 是单独的
`posthoc_exposed_test` 后续评估。

- [统一 Pipeline 运行与验收](docs/FINAL_PIPELINE_RUNBOOK.md)
- [最终报告内容骨架](report/REPORT_OUTLINE.md)
- [最新 Repair v6 在线 ID/OOD 与端到端测试（post-hoc）](results/REPAIR_V6_FULL_TEST.md)
- [Repair v6 复现与运行说明](docs/REPAIR_V6_RUNBOOK.md)
- [展示材料内容骨架](poster/PRESENTATION_OUTLINE.md)
- [数据与 Executor 最终报告章节](report/FINAL_REPORT_MEMBER_A_SECTIONS.md)
- [模型、checkpoint、训练数据与硬件溯源](docs/MODEL_PROVENANCE.md)

## 结果口径

- **V4 formal ID/OOD**：锁定正式配置和 162 对逐样本记录在
  `results/final_pipeline_v4_{id,ood}/`。其中 Direct 是冻结损坏路径的
  **Direct Candidate**，不是 Direct Generation；Generator 在该 Dataset
  Candidate 模式中未调用。
- **V5**：只用于 Dev 选择与诊断，不是正式 Test 结果。
- **V6**：后续模型的 `posthoc_exposed_test` 结果，保留其后验评估标签，不替代 V4。
- **审计与配对分析**：运行
  `python scripts/audit_final_pipeline_results.py` 和
  `python scripts/analyze_final_pipeline_pairs.py`。结果分析只读取逐样本记录。
- **V6 可移植入口**：`python scripts/run_v6_locked_evaluation.py --help`。
  各路径可以覆盖，但数据与 checkpoint 哈希必须继续匹配锁定配置；Runner
  不下载权重，也会拒绝尚未从 Git LFS 物化的指针文件。

冻结版本为 `project6-6x6-seed42-20261116`。共享 Train/Dev 分别有 17,510 和 2,517 条基础记录。Part 1 历史训练子集总计 4,000 条（Generation 1,000、Verification 1,500、Repair 1,500）。最终数据预算使用 Generation 2,000、Verification 1,000、Repair 1,000；Dev 使用 100 / 50 / 50。历史数据与最终数据不得混成一次正式实验。冻结 ID/OOD 条件有 162 组配对。
