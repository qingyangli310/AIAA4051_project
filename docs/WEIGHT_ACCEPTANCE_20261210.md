# 2026-12-10 权重与真实 Dev 验收

基线为 main `162b1be52d3ca13d907e892b1acfb02d004d58ff`。开始前可用空间约 104 GiB，五个对象共 2,914,422,577 字节。使用通过官方发布 SHA-256 校验的 Git LFS 3.8.1 arm64，在独立工作树与临时缓存下载。原提交的五个对象 OID 与锁定配置、模型溯源表一致。实际文件校验另行计算，详见 [机器可读记录](../results/weight_acceptance_20261210.json)。

| 必需资产 | 下载 | 工作树 | 实际 SHA 校验 |
|---|---|---|---|
| Generator v9 | 首次 180 秒超时，重试仅收到部分字节 | 指针 | 未验证 |
| Verifier v7 Encoder | 首次 180 秒超时，重试仅收到部分字节 | 指针 | 未验证 |
| Verifier v7 Movement Head | 下载完成 | 实体文件 | 通过，`73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35` |
| Repair v6 Resume Trace | 首次 180 秒超时，重试仅收到部分字节 | 指针 | 未验证 |
| Flan-T5-base | 两次尝试均只收到部分字节 | 指针 | 未验证 |

并发传输在抽查时每个大对象约 13–15 MB。以当时观测速率估算仍需数小时，本次终止传输，退出码 143。该证据表明四个远端对象开始传输，完整可获取性仍未确认。Movement Head 首次 checkout 输出客户端未配置，添加命令级 LFS filter 后成功物化。完整进度在本机 `/tmp/project6-lfs-progress.log`，客户端批次输出在 `/tmp/project6-lfs-batch.log`。

真实 Dev smoke 状态为 **BLOCKED，执行 0/3 条**。CPU 环境安装了 PyTorch 2.6.0 和 Transformers 4.57.6。锁定运行入口在模型加载前拒绝了仍为指针的 Generator 文件。12 月 6 日 CUDA smoke 保留其原有记录。

## 复现命令

在新克隆或专用工作树运行，先确认剩余磁盘同时容纳下载缓存和物化副本。安装 Git LFS 后，仅获取锁定主流程资产。检查机器审计输出中五个文件的 `working_tree_sha256` 与 `expected_sha256` 一致，再执行 Dev smoke。

```bash
git lfs install --local
paths="artifacts/generation_trace_v9/checkpoint-final/model.safetensors,artifacts/verifier_v7/checkpoint-best/model.safetensors,artifacts/verifier_v7/checkpoint-best/step_head.safetensors,artifacts/repair_v6_resume/checkpoint-final/model.safetensors,external/flan-t5-base/model.safetensors"
git lfs fetch --include="$paths" --exclude="" origin HEAD
git lfs checkout artifacts/generation_trace_v9/checkpoint-final/model.safetensors \
  artifacts/verifier_v7/checkpoint-best/model.safetensors \
  artifacts/verifier_v7/checkpoint-best/step_head.safetensors \
  artifacts/repair_v6_resume/checkpoint-final/model.safetensors \
  external/flan-t5-base/model.safetensors
python scripts/audit_checkpoint_lfs.py --output /tmp/project6-materialized-weights.json
python scripts/run_v6_locked_evaluation.py --stage smoke --feedback-smoke \
  --device cpu --output-root /tmp/project6-new-dev-smoke
```

`--feedback-smoke` 使用原有锁定超参数与前 3 条 Dev 输入，生成独立的 `pipeline_v6_feedback_smoke`。Self-feedback 路由执行 Text Verifier v9，Executor-feedback 路由使用 Canonical Executor。两个反馈分支均使用 Resume Trace Repair v6，并由 Executor 复核终态。

历史归档中，原始四条件 V6 运行用独立 V4 no-feedback 对照。另一次 Independent V6 No-feedback 实验的报告、SHA 和原始复现脚本仍保留。其逐样本记录与实际 checkpoint 未验证，当前反馈主流程无该权重的交付依赖。
