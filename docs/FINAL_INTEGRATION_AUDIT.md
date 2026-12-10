# 最终整合审计

## 分支与接口

A 的数据冻结、Executor、结果审计与配对分析已迁入。B 的 v9 模型交接包含日志、Dev 运行记录、tokenizer、Flan-T5-base 元数据和 LFS 指针。C 的 V6 Executor-only runner 和 smoke 记录已迁入。独有提交逐项去向见 [分支迁移记录](FINAL_BRANCH_MIGRATION_REPORT.md)。

旧 Dataset Candidate 审计提交与现有实现发生冲突。最终采用 main 上覆盖更多校验场景的实现、测试和审计，另接入旧分支仍有用的文档和合成示例。早期 B Day 13 API 的运行证据可在原分支复现。四份 B 作业日志与交接 SHA 清单一致，原始 stderr 的进度控制字符与空格已保留。

## 数据与实验

冻结版本 `project6-6x6-seed42-20261116` 使用 seed 42。Train、Dev、Held-out 分别核验 17,510、2,517、4,989 行，环境数 572、82、163，三集合无交叉。七个 PPNL 源文件与 26 个派生文件 SHA 匹配。511 条排除记录可追溯。正式 ID/OOD 各 162 条，同环境逐对匹配。完整 Held-out 在授权本地副本原地读取。

V4 formal ID/OOD 结果及其配对分析通过只读复核。V9 对 Trace v1 的配对分析与提交版逐字节一致。V6 的三组逐样本记录均使用 `posthoc_exposed_test`。复核 486 条候选及 1,944 个条件终态，并核对报告完整汇总、BFS 最优长度、输入 SHA、解码参数和 Verifier 指纹。结果见 [V6 审计 JSON](../results/v6_archived_records_audit_20261206.json)。

| V6 归档组 | Direct | Self-feedback | Executor-feedback | 原始独立 No-feedback v4 |
|---|---:|---:|---:|---:|
| ID 损坏候选 | 0/162 | 139/162 | 148/162 | 98/162 |
| OOD 损坏候选 | 0/162 | 146/162 | 152/162 | 84/162 |
| Generator v9 真实输出 | 123/162 | 147/162 | 153/162 | 123/162 |

ID/OOD Direct 使用冻结候选。真实 Generator 组使用 Generator v9 生成。Self-feedback 取 Text Verifier 诊断，Executor-feedback 取真实执行诊断。后续独立 V6 no-feedback 从 Generator 权重单独训练，发布摘要记录 ID 和 OOD 各 122/162。其输入 SHA 与 V6 配置匹配，仓库内缺逐样本输出和实际权重，无法重算该列。见 [独立基线摘要](../results/repair_v6_independent_no_feedback_report.json)。

## 外部证据

12 月 10 日以当前 main 重新获取五项主流程 LFS 权重。Movement Head 已物化且实际 SHA-256 通过。后续复验以现有部分字节发起 Git LFS 续传，本机四个大对象仍保留部分下载。GitHub runner 上五项实际权重 SHA-256 全部匹配，真实 Dev 三条全部完成，0 异常，两个反馈分支各完成一次真实 Repair。12 月 6 日的 C Executor smoke 与 B 的三条 Dev 实跑继续作为历史证据。[下载日志与复现命令](WEIGHT_ACCEPTANCE_20261210.md)

- B 提供作业 909760 的 `obstacle_pairs_v5` Train1000、Dev50、构建代码和 150 对映射。若仍保留 Trace v1 历史可复现要求，提供原作业的 checkpoint、GPU 和软件版本凭证。
- 历史独立 V6 no-feedback 的证据仍限于已归档摘要，当前无单独权重交付要求。若要复核历史数值，可补原始逐样本输出。历史 V4 独立模型的实际权重位置和 Resume Trace v6 的训练环境仍未核实。已归档的 SHA、参数和推理环境见 [模型溯源](MODEL_PROVENANCE.md)。
