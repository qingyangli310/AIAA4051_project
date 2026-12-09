# 实验进度与版本索引

[最终整合审计](FINAL_INTEGRATION_AUDIT.md)记录三组 V6 逐样本审计，以及单独归档的 V6 no-feedback 摘要和缺失证据。


| 分类 | 版本 | 证据与适用范围 |
|---|---|---|
| 数据冻结 | A `3d5f188` | [冻结 Manifest](../data/manifests/frozen_dataset_20261116.json)、[审计](../results/data_freeze_audit_20261116.json)、[Train/Dev 交接](MEMBER_A_20261117_DATA_HANDOFF.md)。162 个 ID/OOD 配对，1 条异常。 |
| 正式 Part 1 历史基线 | `93d260d` 实际 CUDA 运行；后续修订至 `7abc640` | [原实验报告](../results/part1_cuda_20261117.md)。匹配 Generation ID 上 T5-small 0/162、BART-base 2/162。后续代码默认值不能当成这次运行的参数。 |
| Dev 诊断 | B v9 `347a10e` | [归档](../artifacts/generation_trace_v9/README.md)、[运行报告](../results/generation_trace_v9/run_report.json)。Flan-T5-base，Train2000 / Dev100，66/100 本地路径诊断，保留最佳 epoch 3 checkpoint 和 Git LFS 指针。v7/v8 原预测与报告保留在同一结果目录。 |
| Dev 诊断 | Repair v3 `dfd42a4` | [结果](../results/repair_v3/README.md)。纯 Generation 66/100，no-feedback Repair 78/100，Executor-feedback 与 shuffled-feedback 都是 80/100。相同结果限制了对具体反馈内容的因果解释。旧 scorer 报告保留，Trace 评分以 `dev_rescored_report.json` 为准。Repair 权重据交接存于团队 CUDA host。 |
| 正式数据候选 | Repair high-quality v2 | [数据说明](../data/repair_high_quality_v2/README.md) 与 `manifest.json`。Train 1000 行来自 500 个不同 base/environment，每个 candidate 保留 no-feedback/executor-feedback 配对；Dev 50 行来自 50 个不同 base/environment。与 Generator v9、Verification high-quality v1 的 base ID 重叠均为 0。v1 checkpoint 不适用于 v2，需重新训练。 |
| Dev 选择 | Repair high-quality v2 Flan-T5-base | [结果](../results/repair_flan_t5_base_high_quality_v2/README.md)。匹配的 2/3 epoch 比较分别为 34/50 与 38/50 Repair Success；选择 3 epoch checkpoint，权重与训练/Dev 数据哈希均已归档。尚未运行冻结 ID/OOD 或完整 pipeline。 |
| 三模型 Dev 联调 | Flan-T5-base integrated v2 | [结果](../results/full_pipeline_dev_flan_v2/README.md)。100/100 行完成、0 异常；Direct 19%，no-feedback 44%，self-feedback 28%，executor-feedback 43%，shuffled-feedback 44%。技术集成完成，但当前结果不支持 feedback-content improvement。 |
| 三模型 Dev 联调 | Flan-T5-base matched-prompt v3 | [结果](../results/full_pipeline_dev_flan_v3_correct_prompts/README.md)。修复 Generator 与 Repair 的 train-inference prompt mismatch 后，100/100 行完成、0 异常；Direct 66%，no-feedback 67%，self-feedback 66%，executor-feedback 67%，shuffled-feedback 67%。三种 Repair 条件在全部 34 个失败候选上输出完全相同，仍不支持 feedback-content improvement。v2 结果已标记为 superseded。 |
| Repair 改进方法 | feedback-localized suffix v4 | [运行说明](REPAIR_V4_RUNBOOK.md)。已完成合规数据与 pipeline 支持：1,000 Train 视图、50 个唯一 Dev 候选、Train/Dev 环境零重叠；已训练 executor-feedback checkpoint，独立 no-feedback baseline 尚待训练。 |
| 三模型 Dev 联调 | Flan-T5-base Repair v4 | [完整结果](../results/full_pipeline_dev_flan_v4_executor_feedback/README.md)。与 v3 相同 Dev100 输入和 Generator/Verifier：Direct 66%，no-feedback 70%，self-feedback 66%，executor-feedback 78%，shuffled-feedback 71%；100/100 完成、0 异常。当前仅训练 executor-feedback v4 checkpoint；no-feedback 分支使用该模型隐藏反馈，独立 baseline 待训练。 |
| 三模型 Dev 联调 | Repair v4 matched baseline | [配对结果](../results/full_pipeline_dev_flan_v4_matched_baseline/README.md)。独立 no-feedback checkpoint 已按相同 500 样本、3 epochs 训练；同批 Dev100：Direct 66%，no-feedback 68%，self-feedback 66%，executor-feedback 78%，shuffled-feedback 71%；100/100 完成、0 异常。此结果取代上行的 70% 作为独立模型对照。 |
| Verifier Dev 消融 | Natural collision augmentation v2 | [结果](../results/full_pipeline_dev_flan_v4_natural_verifier/README.md)。用 Train Generator 的 37 个真实 collision 替换等量人工 collision，维持 1,000/50 预算和类别比例；Self-feedback Dev100 仍为 66%，Verifier Macro-F1 为 0.391。未采纳该 checkpoint。 |
| 锁定正式 Test | Repair v4 ID/OOD | [ID](../results/final_pipeline_v4_id/README.md) 与 [OOD](../results/final_pipeline_v4_ood/README.md)。冻结 Dataset Candidate 模式各 162 条、0 运行异常；ID：Direct Candidate 0、Self 48、Executor 89、no-feedback 98、shuffled 88；OOD：0、27、56、84、56。Direct 是冻结候选输入，不是 Direct Generation。逐样本审计和 McNemar 配对分析见 [`final_pipeline_v4_paired_analysis.json`](../results/final_pipeline_v4_paired_analysis.json) 和 [`FINAL_REPORT_MEMBER_A_SECTIONS.md`](../report/FINAL_REPORT_MEMBER_A_SECTIONS.md)。OOD shuffled feedback 0/162 改变，不能作为有效反馈内容对照。锁定配置见 [协议](../configs/final_pipeline_v4_locked.yaml)。 |
| Repair 探索性 Dev 消融 | Feedback suffix v5 | [结果](../results/full_pipeline_dev_flan_v5_suffix/README.md)。只用 Train/Dev，500 feedback Train、50 探索性 Dev，3 epochs。Dev100 correct executor 69%、shuffled 66%、独立 no-feedback v4 68%；34 个自然失败的 suffix 全部可解析，但仅修好 3 个。未采纳 v5，未重跑已曝光的正式 Test。 |
| 后续后验 Test | Generator v9 + TextVerifier v9 + Repair v6 | [完整报告](../results/REPAIR_V6_FULL_TEST.md)。2026-12-01 `posthoc_exposed_test`；ID/OOD 各 162，不能替代 V4 formal。ID/OOD corrupted-candidate Direct 均为 0/162；Executor-feedback 为 148/162、152/162。独立 no-feedback v6 在同一候选集各为 122/162；另有真实 Generator held-out 运行 Direct 123/162、Executor-feedback 153/162。V6 与 V4 不合并，不称为新的盲测。 |
| 后验配对 Verifier 对照 | Text Verifier v9 vs Verification Trace v1，Repair v4 固定 | [机器可读配对分析](../results/frozen_text_v9_repair_v4_paired_analysis.json)。相同 candidate、Repair v4 和配对键 `base_sample_id`：ID 83/162 vs 48/162，OOD 54/162 vs 27/162；精确双侧 McNemar 未校正 p 分别为 1.77e-7、7.43e-6。两组均为已曝光 Frozen Test 的后验重跑，估计对象仅为固定 Repair 下 self-feedback Verifier 的条件差异，不是整个系统的因果效应。V9 与 Trace 的原始 Verifier 输出在两组各 162 条均不同；V9 解析失败为 0，但 Repair 解析失败分别为 ID 23/158、OOD 68/161 次尝试。Executor-feedback Repair v4 和独立 no-feedback Repair v4 是不同归档条件，不混入该对照。见 [Member A 收尾交接](MEMBER_A_FINAL_HANDOVER.md)。 |
| 补充 ID/OOD 诊断 | Repair v4/v5 | [结果与限制](../results/supplemental_id_ood_diagnostics/README.md)。新构造的配对 ID/OOD 各 162 条，三类最终错误原因各 54 条；所有运行 0 异常。v4 correct feedback：ID 80/162、OOD 57/162，高于 shuffled 的 69/162、51/162，但低于独立 no-feedback 的 87/162、76/162。v5 suffix 仅 17/162、10/162，未采纳。该集使用已曝光环境，只能作为补充诊断，不能替代正式盲测。 |
| 文本 Verifier Dev 联调 | Generator v9 + Verifier v9 | [实时 Dev100 结果](../results/generator_v9_verifier_text_v9_dev100/README.md)与[复现说明](VERIFIER_TEXT_V9_RUNBOOK.md)。34/34 撞墙被拦下，32/34 精确定位，61/66 合法路径正确放行。覆盖生成与验证。 |
| 三模型 Dev 联调 | Generator v9 + Verifier v9 + Repair v4 | [HPC 实测](../results/full_pipeline_dev_text_verifier_v9_repair_v4/README.md)。Direct 66%、self-feedback 75%、executor-feedback 78%。模型反馈修好 11 条、修坏 2 条，净增 9 条。100/100 完成、0 异常。 |
| 联调 Pilot | C `6e3c5e9` | [40 ID × 三种条件](MEMBER_C_20261115_16_HANDOFF.md)。使用真实 Executor 与 Mock 模型。 |
| 历史联调 | B `64c49da` | [Day 13](member_b_day13_delivery.md)。8 条往返样例和历史日志，由原分支复现。 |
| 历史 Pilot | A legacy A-4 / Nov14 | `data/samples/legacy_a4_pilot/` 和 `data/samples/nov14_pilot/`。用途和限制见对应 manifest 与交接。 |

v9 权重需要 Git LFS，下载后按归档 README 校验 SHA-256。项目分支保留已发布的配对测试条件。完整 protected processed Held-out 和官方原始 PPNL 需要在授权位置访问。

正式 V4 的逐样本 ID/OOD 对照和三组配对统计已归档。V4 和 V6 的 ID/OOD Direct 都是 Direct Candidate，输入为相同的冻结损坏路径。Direct Generation 结果来自单独的 Generator 运行。no-feedback Repair 与 Direct Generation 是不同实验条件。v9 的 2,000 条 Generation 数据与早期 Part 1 的 1,000 条配置属于不同实验，不能相加成同一训练预算。

当前代码和报告审计入口：[`audit_final_pipeline_results.py`](../scripts/audit_final_pipeline_results.py)、[`analyze_final_pipeline_pairs.py`](../scripts/analyze_final_pipeline_pairs.py)、[`MODEL_PROVENANCE.md`](MODEL_PROVENANCE.md)。

## Flan-T5 Repair and held-out status

The training entry point now recognizes pinned `flan-t5-small` and
`flan-t5-base` model keys. The reproducible Development comparison and frozen
Repair ID/OOD commands are documented in
[`FLAN_T5_REPAIR_RUNBOOK.md`](FLAN_T5_REPAIR_RUNBOOK.md).

The paired 162-row single-error and double-error datasets have been built and
audited. The locked Flan-T5 Repair v4 runs on the frozen ID/OOD conditions are
archived above, as are the later supplemental diagnostics. The frozen runs are
the formal Test record; the supplemental set is diagnostic because its
environments had already been inspected.

The completed Flan-T5-base high-quality Repair Development run selected the
two-epoch checkpoint: 68/90 Repair success, 84/90 parse count, 67/90 exact
match and mean optimality 1.0. The three-epoch comparison reached 65/90 and
showed higher Development loss. These are Repair-only Development results, not
frozen ID/OOD or end-to-end cascade evidence.
