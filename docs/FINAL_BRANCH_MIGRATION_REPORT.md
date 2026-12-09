# 最终分支迁移记录

基线 main 为 `9bbd721e5bd5794eabe443d7331174447eee02e4`。比较远端分支的独有提交及其变更文件。SHA 不同的重放提交按下表追溯。

| 远端分支 | 检查时 HEAD | 迁移或保留决定 |
|---|---|---|
| `codex/a-engineering-closeout-20261205` | `d532b41` | d532b41 的实质变更经 79de088 → 44838ee 迁入。 |
| `codex/a-final-audit` | `f567b83` | f567b83 对应实现已由 cb835ba 纳入 main，候选校验、较完整审计和回归由 1ac26c8 保留。原始分支保留。 |
| `codex/a-final-audit-finalization` | `cb835ba` | 分支头已包含在整合提交祖先。 |
| `codex/consolidate-v6-handoffs` | `c18a2c5` | 四个提交原样进入祖先，迁移点 85fcaa7。 |
| `codex/dataset-candidate-mode` | `f8c75f1` | 后续 Pipeline 已实现候选模式。恢复 fe76af0 / f8c75f1 的示例和设计审计，示例适配 canonical ID，见 60e59da。 |
| `codex/final-engineering-freeze` | `d44835d` | 79de088 / f2d49a6 / 516b07a / d44835d 分别迁入 44838ee / 889b609 / a8345d3 / 3a37475。60e59da 扩展 V6 核验。 |
| `codex/final-pipeline-integration-v2` | `e6e408c` | 分支头已包含在整合提交祖先。 |
| `codex/flan-repair-support-work` | `d41a408` | 分支头已包含在整合提交祖先。 |
| `codex/member-c-v6-handoff` | `df96844` | df96844 经 d4ae995 迁入，包含 Executor-only 运行入口、预检和 smoke 存档。 |
| `codex/pipeline-integration` | `820ccdf` | 分支头已包含在整合提交祖先。 |
| `codex/verification-high-quality-v1` | `eb2bec4` | 分支头已包含在整合提交祖先。 |
| `codex/verifier-v9-frozen-rerun` | `3528ea2` | 分支头已包含在整合提交祖先。 |
| `feature/a-executor` | `3d5f188` | 分支头已包含在整合提交祖先。 |
| `feature/b-generation-trace-v9` | `347a10e` | 分支头已包含在整合提交祖先。 |
| `feature/b-verifier` | `64c49da` | 64c49da 的 Day 13 报告、逐样本输出和历史测试日志已保留。旧 API、脚本、夹具和测试仍由原分支复现，生产入口沿用后续 Pipeline 接口。 |
| `feature/b-verifier-text-v9` | `e6e408c` | 分支头已包含在整合提交祖先。 |
| `feature/c-repair-evaluation` | `6e3c5e9` | 分支头已包含在整合提交祖先。 |
| `feature/c-repair-pipeline` | `e3927b6` | 分支头已包含在整合提交祖先。 |
| `feature/part1-complete` | `7abc640` | 分支头已包含在整合提交祖先。 |
| `feature/repair-v3-integration` | `dfd42a4` | 分支头已包含在整合提交祖先。 |
| `fix/v9-generator-prompt` | `a5199ca` | a5199ca 的 prompt 格式修复及 Dev100 归档已在当前树，Adapter 保留后续扩展。 |
| `integration/project6-unified` | `1168d45` | 分支头已包含在整合提交祖先。 |
| `member-b/v9-handoff` | `00ba058` | abbb07b / 00ba058 经 5111fc4 / b05b8d7 迁入。c18a2c5 补充训练输入缺项。 |
