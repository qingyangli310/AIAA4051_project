# 最终工程验收

| 项目 | 状态 | 实际结果 |
|---|---|---|
| 分支迁移 | PASS | 三位成员交付和历史边界见迁移报告。 |
| Python 3.12 与全仓 pytest | PASS | 175/175，100%，0 失败、0 跳过。使用固定 pytest 8.4.2 与 PyYAML 6.0.3。全量模型依赖安装受当前环境的 registry 访问限制。 |
| 编译、导入与接口 | PASS | compileall、测试导入及 Generator、Verifier、Repair 的接口回归通过。 |
| 冻结数据 | PASS | 三个 split 逐条、26 项派生 SHA、来源和环境隔离通过。 |
| Executor 与 symbolic smoke | PASS | Executor 回归通过。Dev10 符号 Pipeline 与单条合成 Dataset Candidate 运行通过，覆盖数据流和路由。 |
| V4、V6 与配对分析 | PASS | 已归档逐样本结果通过审计。V6 独立 no-feedback 摘要与输入 SHA 可核验，逐样本结果未验证。 |
| 真实权重与训练复现 | BLOCKED | 六个 LFS 指针匹配，原 V4 独立 checkpoint 缺失。B 训练输入和 C 独立基线证据待补。 |
| Engineering Complete | 待验收 | 当前本地代码和数据检查通过，模型资产、独立基线逐样本验证及 GitHub CI 独立记录。 |

[完整 pytest 日志](FINAL_ACCEPTANCE_PYTEST.log) · [整合审计](FINAL_INTEGRATION_AUDIT.md) · [分支迁移](FINAL_BRANCH_MIGRATION_REPORT.md)

复现命令从仓库根目录运行：

```bash
uv run --python 3.12 --with pytest==8.4.2 --with pyyaml==6.0.3 python -m pytest -ra
python3.12 -m compileall -q src scripts tests
python3.12 scripts/audit_final_pipeline_results.py
python3.12 scripts/analyze_final_pipeline_pairs.py
python3.12 scripts/audit_checkpoint_lfs.py
python3.12 examples/dataset_candidate_mode.py
```

全量数据审计使用 `scripts/audit_member_a_closeout.py --heldout-payload` 指定授权副本，同时用 `--output` 指定新的报告路径。[运行指南](FINAL_PIPELINE_RUNBOOK.md)
