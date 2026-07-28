# Accident Rights Agent

比赛版目标：在 AMD Radeon GPU + ROCm 上全流程本地运行的交通事故证据还原、责任分析与权益任务 Agent。

当前仓库只覆盖第一阶段：AMD 环境核验、本地多模态模型服务、冒烟验证和基线性能记录。核心模型调用必须指向 `http://127.0.0.1:8000/v1`，禁止使用公共 Qwen、DeepSeek 或其他远程模型 API。

## 2026-07-28 实例验收结果

| 项目 | 已验证结果 |
|---|---|
| GPU | AMD Navi31 / `gfx1100`，48 GB GDDR6 |
| ROCm | 7.2.1 |
| Python / PyTorch | 3.10.12 / `2.9.1+gitff65f5b` |
| vLLM | `0.16.1.dev0+g89a77b108.d20260318` |
| 主模型 | `Qwen/Qwen3-VL-8B-Instruct`，BF16，17 GB 本地权重 |
| 服务 | `127.0.0.1:8000`，内核监听检查通过 |
| 冒烟 | models、文本 JSON、单图 JSON、8 帧时序 JSON 全部通过 |
| 正式基线 | 20/20 成功，并发 1；TTFT P50/P95 87/88 ms |
| 基线解码 | 平均 27.46 token/s；端到端 P50/P95 2.82/2.97 s |
| 基线 GPU | 峰值利用率 100%，显存 44,246 MB，功耗 175 W |

Qwen3-VL 已在四小时兼容性门内通过，因此没有切换到 Qwen2.5-VL。

## 已冻结的部署方式

- 使用 Radeon Cloud 的 Notebook/GPU 实例。若模板仍显示旧版 Storage 字段，
  选择 `Persistent (PVC)`；若当前 UI 显示 `Legacy Workspace Mode`，选择
  `SSD + legacy replication`，并在下载模型前完成重建持久性验证。
- 不使用平台的公共免费模型 API。
- 不使用 `vLLM Model API` 模板作为核心链路，因为官方模板要求模型监听 `0.0.0.0:8000`。
- vLLM 只监听 `127.0.0.1:8000`；Agent 与模型位于同一实例。
- 首选 `Qwen/Qwen3-VL-8B-Instruct`。
- Qwen3-VL 从第一次兼容性尝试起四小时内未通过全部冒烟测试，切换到 `Qwen/Qwen2.5-VL-7B-Instruct`。
- 当前 Navi/RDNA 镜像必须设置 `FLASH_ATTENTION_TRITON_AMD_ENABLE=TRUE`。
- 基线显式使用 `--no-enable-prefix-caching`，后续优化组再开启 Prefix Cache。

## 目录

```text
app/
  policy/local_only.py           本地端点强制器
artifacts/                        环境、冒烟和性能记录（默认不提交）
benchmarks/
  baseline.py                    流式基线性能脚本
  reports/
config/
  model.env.example              模型配置样例
docs/
  EXECUTION_LOG.md               每步命令、输出、失败原因和下一步
  MODEL_DECISION.md              模型兼容性决策门
  RADEON_CLOUD_HANDOFF.md        登录、PVC 模板和实例启动接管清单
scripts/
  environment_fingerprint.py     GPU/ROCm/Python/PyTorch/vLLM 环境指纹
  generate_smoke_frames.py       生成可复现的单图与8帧合成测试图
  model_gate.py                  四小时兼容性计时
  record_gpu_metrics.sh          amd-smi 指标记录
  run_baseline.sh                GPU 记录 + 基线测试
  serve_vllm.sh                  仅监听 127.0.0.1 的 vLLM
  summarize_gpu_metrics.py       将 amd-smi 原始日志汇总为 JSON
  verify_endpoint.py             models/文本/单图/8帧验证
  verify_loopback_listener.py    无 ss 时从 /proc 验证监听地址
  verify_local_only.sh           扫描远程模型调用并检查监听地址
tests/
```

## 在 Radeon Cloud GPU 实例上执行

以下命令均在仓库根目录运行。先确认模板使用 PVC，或在新版 UI 中使用
`SSD + legacy replication`，再打开 Notebook Terminal。

### 1. 记录环境指纹

```bash
/opt/venv/bin/python scripts/environment_fingerprint.py
```

重点检查：

- `amd-smi` 和 `rocminfo` 能识别 GPU；
- PyTorch 的 `torch.version.hip` 非空；
- `torch.cuda.is_available()` 为 `true`（PyTorch ROCm 沿用 `torch.cuda` API）；
- Python 与已安装的 ROCm vLLM wheel 匹配。

### 2. 启动四小时兼容性计时

```bash
/opt/venv/bin/python scripts/model_gate.py start
/opt/venv/bin/python scripts/model_gate.py status
```

### 3. 启动本地 vLLM

模型文件位于持久化卷：

```text
/persistent/models/Qwen3-VL-8B-Instruct
```

当前实例不能直连 Hugging Face，但能访问 ModelScope；模型通过隔离的
`/persistent/tools/modelscope-venv` 下载，未改动预装 `/opt/venv`。

```bash
cp .env.example .env
set -a
source .env
set +a
bash scripts/serve_vllm.sh
```

服务必须显示监听 `127.0.0.1:8000`。另开一个 Terminal 执行：

```bash
bash scripts/verify_local_only.sh
```

### 4. 冒烟验证

先生成可复现的合成测试图，再运行四项验证：

```bash
/opt/venv/bin/python scripts/generate_smoke_frames.py
/opt/venv/bin/python scripts/verify_endpoint.py models
/opt/venv/bin/python scripts/verify_endpoint.py text
/opt/venv/bin/python scripts/verify_endpoint.py image \
  --image-path data/smoke/single/synthetic_intersection.png
/opt/venv/bin/python scripts/verify_endpoint.py frames \
  --frames-dir data/smoke/frames
```

这些合成图片只验证多模态链路，不是事故责任评测样本。

全部通过后：

```bash
python3 scripts/model_gate.py record --result pass --reason "models/text/image/frames all passed"
```

失败时记录真实原因：

```bash
python3 scripts/model_gate.py record --result fail --reason "<错误摘要>"
python3 scripts/model_gate.py status
```

如果状态要求降级：

```bash
export MODEL_ID=/persistent/models/Qwen2.5-VL-7B-Instruct
export SERVED_MODEL_NAME=Qwen/Qwen2.5-VL-7B-Instruct
bash scripts/serve_vllm.sh
```

### 5. 记录 GPU 与基线性能

```bash
bash scripts/run_baseline.sh
```

默认执行一次预热、20 个正式请求、并发 1，并记录：

- TTFT P50/P95；
- 端到端延迟 P50/P95；
- 输出 token/s（服务返回 usage 时）；
- 成功率；
- 推理期间 `amd-smi` 输出。

可覆盖参数：

```bash
BENCH_REQUESTS=20 BENCH_CONCURRENCY=2 GPU_RECORD_SECONDS=180 \
  bash scripts/run_baseline.sh
```

紧凑基线报告保存在 `benchmarks/reports/`。环境指纹、vLLM 原始日志、
冒烟结果和 AMD SMI 原始采样保存在 `artifacts/`；这些运行产物默认被
`.gitignore` 排除，提交前只选择需要公开的脱敏结果。

## 本地安全红线

`app/policy/local_only.py` 会拒绝：

- 非 `http` 协议；
- 非 `127.0.0.1`、`localhost` 或 `::1` 主机；
- 非 `8000` 端口；
- URL 用户名、密码、查询参数或片段；
- `/v1` 之外的路径。

最终 Demo 配置中不得出现公共模型 Base URL 或云端模型 API Key。

## 官方依据

- [AMD Radeon Cloud User Guide](https://github.com/AMD-DEV-CONTEST/Radeon-hackathon-2026-07/blob/main/Radeon-Cloud-User%20Guide/README.md)
- [vLLM AMD ROCm 安装说明](https://docs.vllm.ai/en/stable/getting_started/installation/gpu/)
- [vLLM 支持模型列表](https://docs.vllm.ai/en/latest/models/supported_models/)
- [vLLM Qwen3-VL 使用指南](https://docs.vllm.ai/projects/recipes/en/stable/Qwen/Qwen3-VL.html)
- [Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct)
- [Qwen2.5-VL-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct)
