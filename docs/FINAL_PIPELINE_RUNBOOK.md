# 最终 Pipeline 运行与验收

当前推荐组合使用 Generator v9、Text Verifier v9 和 Resume Trace Repair v6。[V6 运行指南](REPAIR_V6_RUNBOOK.md)包含 Executor-only 的真实 Dev 路径。符号验收使用下方 Dev 命令或 `python examples/dataset_candidate_mode.py`。V4 保留历史正式结果。V6 的只读复算入口为 `python scripts/audit_v6_archived_records.py`，该脚本只更新派生审计输出。


## 当前冻结状态

V4 的 ID/OOD 正式运行已完成，逐样本结果分别位于
`results/final_pipeline_v4_id/` 和 `results/final_pipeline_v4_ood/`。这批
Held-out 已公开在仓库中，属于已曝光 Test；本指南不要求也不授权再次模型运行。
复核这些结果请运行只读审计和配对分析：

```bash
python scripts/audit_final_pipeline_results.py
python scripts/analyze_final_pipeline_pairs.py
```

V4 使用 [`configs/final_pipeline_v4_locked.yaml`](../configs/final_pipeline_v4_locked.yaml)。
其中 `Direct` 是 Dataset Candidate 的原始损坏输入，Generator 不运行；真正的
Direct Generation 要看单独的 Generator 运行记录，不能从这组 V4 Candidate
实验推断。

## 当前实现

`scripts/run_full_pipeline.py` 已连接以下真实接口：

1. 本地 seq2seq Generator checkpoint；
2. 严格 Trace 或动作解析；
3. 本地 seq2seq Verifier checkpoint；
4. 本地 seq2seq Repair checkpoint；
5. 项目 canonical deterministic Executor；
6. Success、Feasibility、Optimality、Verification Macro-F1、首错定位、Repair Success 和 End-to-End Success 汇总。

Generator 对每个网格只推理一次。所有实验条件复用同一候选，逐样本结果保存在
`records.jsonl`，汇总与数据哈希保存在 `report.json`。单样本异常会被记录，不会中断批量运行。

## 本地符号验收

该命令只验证数据流、结果结构和指标，不代表语言模型成绩。

```bash
python scripts/run_full_pipeline.py \
  --data data/part1/generation_dev.jsonl \
  --output results/pipeline_symbolic_smoke \
  --split diagnostic \
  --limit 10 \
  --symbolic
```

## Dev 真实模型联调

所有模型修改、重训和消融决定必须在 Dev 上完成。

```bash
python scripts/run_full_pipeline.py \
  --data data/part1/generation_dev.jsonl \
  --output results/final_pipeline_dev \
  --split dev \
  --generator-checkpoint /path/to/generator \
  --verifier-checkpoint /path/to/verifier \
  --repair-checkpoint /path/to/repair \
  --generator-output-format trace_only \
  --repair-output-format trace_only \
  --conditions direct no_feedback self_feedback executor_feedback \
    shuffled_executor_feedback
```

Shuffled feedback 在相同候选长度的失败样本之间轮换，优先选择首错位置或错误类型
不同的反馈，同时确保错误步骤仍满足格式约束。每条记录保存反馈来源环境、是否真正
轮换以及反馈内容是否发生变化。未真正改变反馈内容的样本不应计入反馈依赖结论。

## 正式 Test 状态

V4 的锁定配置和 ID/OOD 结果均已存在，Held-out 已曝光。不得为复核修改
`configs/final_pipeline_v4_locked.yaml` 或再次运行冻结 Test。只读复核命令见本页
顶部。V6 另有 `posthoc_exposed_test` 标记的后验结果，不能替换 V4 formal 结果。

后续新实验只有在团队先定义未曝光且独立保留的评估数据、冻结配置与数据哈希后，
才可以形成新的 Test 协议。当前已公开的 162 对不满足新盲测条件。

## Dataset Candidate 接口

正式 ID/OOD 记录通过 `--candidate-source dataset` 读取固定候选，并用
`--candidate-condition id_single_error` 或 `ood_double_error` 声明输入类型。此模式
不调用 Generator；报告中的 Direct 表示直接执行输入候选。Loader 只接受经过字段和
canonical environment ID 校验的候选；最优路径长度只在可信字段与 BFS 一致时评分，
否则标记为不可评分。接口回归在安全 fixture 上验证：

```bash
python -m pytest tests/test_dataset_candidate_mode.py -q
```

不要用冻结 ID/OOD 文件作为开发 smoke 输入。逐样本正式记录的检查由只读审计脚本完成。

## 外部资源与复现限制

当前 checkout 的模型大文件是 Git LFS 指针，且没有 Git LFS 客户端/本地对象缓存。
V6 runner 接受数据与 checkpoint 路径覆盖，但会对每个输入强制校验锁定 SHA-256，
不会下载文件、改用其他权重或覆盖已存在输出。具体缺失项和训练硬件溯源见
[`MODEL_PROVENANCE.md`](MODEL_PROVENANCE.md)。模型推理只能在获得对应真实权重后复现；
现有 formal 与 post-hoc 结果应通过记录审计，不以 Symbolic 输出替代。
