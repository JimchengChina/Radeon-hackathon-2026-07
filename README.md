# Accident Rights Agent

比赛版目标：在 AMD Radeon GPU + ROCm 上全流程本地运行的交通事故证据还原、责任分析与权益任务 Agent。

当前仓库已完成两个阶段：

1. AMD 环境核验、本地多模态模型服务、冒烟验证和基线性能；
2. Case Intake、不可变原始文件、PDF/图片/短视频还原、Evidence Graph、
   本地 VLM 事实抽取、时间线、冲突检测与审计记录。

核心模型调用必须指向 `http://127.0.0.1:8000/v1`，禁止使用公共
Qwen、DeepSeek 或其他远程模型 API。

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

## Case Intake 与证据还原

### 数据安全边界

- 每宗案件使用独立目录与 SQLite 数据库；
- 原始文件计算 SHA256 后原子复制，重复文件按哈希去重；
- 拒绝路径穿越、符号链接、空文件、伪造扩展名和超限文件；
- 原始文件不做有损压缩；关键帧、PDF 页面图和模型响应均为可再生产物；
- 每条模型事实必须引用已存在的 Evidence Node，否则整次响应失败；
- 模型事实一律为 `unverified`，自报置信度最高 0.9，有不确定项时最高 0.7；
- 本阶段只提取可见/原文事实，不判断责任、赔偿、违法或主观状态。

### 本地命令

Radeon Cloud 上先安装唯一缺失的 PDF 依赖：

```bash
bash scripts/setup_evidence_deps.sh
```

创建案件并接收材料：

```bash
./scripts/evidence_python.sh -m app.cli create-case \
  --case-id CASE-DEMO-001

./scripts/evidence_python.sh -m app.cli ingest CASE-DEMO-001 \
  /path/to/dashcam.mp4 --role dashcam_video

./scripts/evidence_python.sh -m app.cli ingest CASE-DEMO-001 \
  /path/to/accident-determination.pdf --role accident_determination
```

查看缺件、执行还原和导出：

```bash
./scripts/evidence_python.sh -m app.cli intake CASE-DEMO-001
./scripts/evidence_python.sh -m app.cli reconstruct CASE-DEMO-001
./scripts/evidence_python.sh -m app.cli export CASE-DEMO-001 \
  --output artifacts/case-demo-export.json
```

视频解析使用 OpenCV 固定间隔与场景变化候选，过滤严重模糊、过暗/过亮
和近重复帧，最多保留 24 帧。原生 PDF 保留页码与文本；扫描页自动渲染成
本地图像，再送入同实例 Qwen3-VL。单次视觉调用最多八张图。

### 本地 API

```bash
bash scripts/serve_api.sh
```

API 默认只监听 `127.0.0.1:8080`，拒绝 `0.0.0.0`。上传接口使用单文件
原始请求体，文件名和材料角色通过 query 参数传入；核心模型仍只访问
`127.0.0.1:8000`。

### 2026-07-28 真实实例验收

| 验收 | 结果 |
|---|---|
| 本地/远端单元测试 | 本地 26 项发现、25 项通过、API 1 项预期跳过；Radeon Cloud 26 项全通过 |
| 单图案件 | 1 来源、1 节点、4 条带引用的待核验事实 |
| 短视频 + 原生 PDF | 2 来源、4 节点、18 条事实、4 个时间线事件 |
| 扫描 PDF | `is_scanned=true`，页面渲染路径与页码可回溯，4 条事实 |
| 图像重建 GPU 峰值 | 100% GPU、44,247 MB VRAM、172 W |
| 本地红线 | 运行时代码无公共模型端点，端口 8000 仅 loopback |

上述均为合成链路样例，只证明工程链路和证据引用，不代表真实事故识别
准确率。合成视频中模型对简化车辆图形的类别描述并不总是准确，因此事实
保持 `unverified`，后续必须经过冲突检查和人工核验。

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
