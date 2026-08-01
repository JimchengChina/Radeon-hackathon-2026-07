# AMD 性能优化与质量修复执行报告

本报告只使用本轮本地回归日志与 Radeon Cloud 实际运行日志。并发数据来自同一 Case Capsule、同一 Qwen3-VL-8B 模型、相同输出上限和统一 Prefix Cache 预热，不包含估算性能数字。

## 执行状态

- 实验提交：`3159f1a`。
- 质量与并发工具提交：`d11d9da`。
- GitHub：`ui/aug2-e2e` 已推送到 `contest-fork/ui/aug2-e2e`。
- Radeon staging：`/persistent/experiments/aug3-memory-sparse-20260801`。
- 正式版本仍指向 `4a67367`；未切换 symlink，未覆盖模型、Qdrant 索引或 SQLite checkpoint。
- 模型：`Qwen/Qwen3-VL-8B-Instruct`，ROCm/vLLM，Prefix Cache enabled。

## ID 类型校验

Evidence Verifier 现在检查字段语义与 ID 前缀：

- `fact_ids` 只接受 `FACT-`。
- `evidence_ids`/`source_node_ids` 只接受 `NODE-`、`EVID-`、`SRC-`。
- Law ID 放入 Evidence ID 字段会产生阻断级 `EVIDENCE-EVIDENCE-ID-TYPE-MISMATCH`，无法通过 Policy Gate。

这直接覆盖了原 MEM-03 Baseline 中模型把 Law ID 写入 Evidence ID 的真实失败。

## RAG 引用准确率修复

修复包含两部分：为 12 个自然语言评测问题增加可审计的法律检索查询；按本地权威语料标题核对并修正错误金标准。其中 `CN-REG-CALI-2019` 实际是《机动车交通事故责任强制保险条例》，不属于车辆参数检定材料；冲突证据问题改为引用说明交通事故认定书可被反证的司法解释。

| 配置 | 修复前 Recall | 修复后 Recall | 修复前 Citation accuracy | 修复后 Citation accuracy | Radeon latency |
|---|---:|---:|---:|---:|---:|
| top12-rerank3 | 0.708 | 1.000 | 0.375 | 0.958 | 0.387 s |
| top8-rerank3 | 0.667 | 0.889 | 0.375 | 0.958 | 0.384 s |
| top4-rerank3 | 0.431 | 0.681 | 0.375 | 0.958 | 0.390 s |

Top-12/rerank-3 的最终检索 Verifier score 为 98.125。Rerank 5 引入更多非金标准引用并增加 token，因此继续推荐 rerank 3。

## MEM Baseline 与 Case Capsule

| 指标 | Full context | Case Capsule | 变化 |
|---|---:|---:|---:|
| Input tokens | 11,807 | 8,817 | -25.32% |
| TTFT（冷请求） | 8.939 s | 5.513 s | -38.33% |
| TPOT | 40.85 ms | 40.06 ms | -1.92% |
| Total latency | 24.748 s | 18.133 s | -26.73% |
| VRAM peak | 43,820 MB | 43,820 MB | 0 MB |
| Protected fields | — | 101/101 | 100% |

## Radeon concurrency 1/2/4

实验时间：2026-08-01 14:59:17–15:00:43 UTC。每档 4 个真实请求，输入均为 8,817 tokens，平均输出 294 tokens，max tokens 为 700；开始前统一预热 1 次。

| Concurrency | TTFT p50/p95 | TPOT p50/p95 | Latency p50/p95 | Output tok/s | Speedup | Scaling efficiency | Verifier | GPU mean/peak | VRAM peak | Power peak |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.081/0.081 s | 40.06/40.07 ms | 11.816/11.820 s | 24.86 | 1.00x | 100.0% | 100% | 99.2/100% | 43,820 MB | 200 W |
| 2 | 0.163/0.245 s | 41.46/41.69 ms | 12.311/12.461 s | 47.75 | 1.92x | 96.0% | 100% | 98.8/100% | 43,820 MB | 183 W |
| 4 | 0.138/0.138 s | 46.90/47.03 ms | 13.878/13.879 s | 84.54 | 3.40x | 85.0% | 100% | 100/100% | 43,820 MB | 207 W |

统一预热后的 TTFT 与冷请求 TTFT 不是同一口径；前者用于并发服务能力，后者用于端到端首次请求。原始日志同时保留两组数据，未混合计算。

## 决策

- 比赛现场单案件或低延迟交互：建议 concurrency 2。相比 c1，吞吐为 1.92 倍，p95 延迟只增加约 5.4%。
- 批量评测或多人并行：建议 concurrency 4。吞吐为 3.40 倍，p95 延迟增加约 17.4%，且 4/4 请求全部通过 Verifier。
- 不建议在比赛前直接提高到 concurrency 8：当前 GPU 已接近持续 100%，VRAM 约 43.8 GB，应先做不少于 30 分钟的稳定性和 OOM soak test。

## 验证结果

- 本地：151 passed、1 skipped；Ruff passed；mypy 97 source files passed。
- Radeon staging：13 targeted tests passed；Ruff passed；mypy 22 source files passed。
- 并发 1/2/4：12/12 measured requests Verifier passed，quality score mean 均为 100。

## 原始文件

- `experiments/results_amd_optimized/concurrency/amd_concurrency_results.json`
- `experiments/results_amd_optimized/concurrency/amd_concurrency_results.csv`
- `experiments/results_amd_optimized/rag/rag_grid_results.json`
- `experiments/results_amd_optimized/rag/rag_grid_results.csv`
