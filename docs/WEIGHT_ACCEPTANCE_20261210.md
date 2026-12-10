# 2026-12-10 权重与真实 Dev 验收

最终验收以文末的 GitHub runner 实体权重与推理证据为准。以下保留本地下载与预检记录。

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

## 续传复验

本地磁盘剩余约 103 GiB。普通重试新建临时文件并从零开始。依据 [Git LFS 3.8.1 的 HTTP 下载实现](https://github.com/git-lfs/git-lfs/blob/v3.8.1/tq/basic_download.go)，将保留的前缀复制到独立缓存的 `incomplete/<OID>.part` 后，逐个调用 LFS fetch。四个对象均从已保留的区间继续传输。每次验证窗口为 90 秒，完整权重仍需更长传输时间。

| 资产 | 起始字节 | 保留前缀字节 |
|---|---:|---:|
| Generator v9 | 169010883 | 175579858 |
| Verifier v7 Encoder | 70273786 | 79526936 |
| Repair v6 Resume Trace | 47495712 | 73416704 |
| Flan-T5-base | 22525576 | 37471740 |

本地再次校验 Movement Head 的实际字节，四个大对象的工作树文件仍为指针。现有前缀保存在 `/tmp/project6-lfs-final-resumed/incomplete/`，可用 `git -c lfs.storage=/tmp/project6-lfs-final-resumed -c lfs.concurrenttransfers=1 lfs fetch ...` 继续。上述数值是下载进度。见 [续传复验 JSON](../results/weight_acceptance_resume.json)。

本地 Python 3.12 全仓 176 项通过。编译、差异空白检查、冻结数据 26 项派生文件哈希和 V4/V6 归档只读审计通过。完整本地下载和回归日志保存在工作区旁的 `project6_acceptance_logs` 目录。GitHub runner 的真实权重验收另行记录。

## GitHub runner 最终验收

[真实模型验收 Run 48478649759](https://github.com/qingyangli310/AIAA4051_project/actions/runs/48478649759) 在 Linux CPU 环境通过。五项权重依次由 Git LFS 下载、物化，再逐文件计算实际 SHA-256，与锁定配置和模型溯源完全一致。本机四个大权重前缀继续保留，以下通过结论适用于 GitHub runner。

| 资产 | 实际 SHA-256 |
|---|---|
| Generator v9 model | `bbf45876009d69b0907a36066ae55404496f34455175f18c3ae934df49aafaf9` |
| Verifier v7 model | `70d2bc4aa8ae9296bf7a019fc26a8e176afc0b3f04a1e936f4d4d13dbeb582c2` |
| Verifier v7 movement head | `73587dccdb34b1eddf49c51b5f7cc92d0888a862035139f6357f528886d90c35` |
| Repair v6 model | `aaa1a63abf0da7fa18c972113f002f42b11d7538c77d179cef308e6d416ebbea` |
| Flan-T5 base model | `1dfb70afdcedceb9f9fae2f9b68e004ad934361fb35b9b2bd50b45ea90790fc8` |


锁定 Dev 的 3 条样本全部完成，0 次运行异常。Text Verifier v9 调用 3 次。Direct 成功 2/3，Self-feedback 和 Executor-feedback 各 3/3。第 1 条样本在两个反馈条件分别调用 Repair v6 一次，每次生成 4 个 beam 候选，均解析成功且到达目标。9 个分支终态经本地 Canonical Executor 独立重放一致。

[模型哈希及资产路径](../results/project6_final_dev_smoke/weights.json) · [验收摘要](../results/project6_final_dev_smoke/acceptance.json) · [三条 Dev 记录](../results/project6_final_dev_smoke/records.jsonl) · [报告及实际 checkpoint 路径](../results/project6_final_dev_smoke/report.json)
