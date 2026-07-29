# 3—5 分钟固定演示路线

目标时长：4 分 20 秒

运行模式：`DEMO_MODE=mock bash scripts/run_demo.sh`

主案件：`CASE-GOLDEN-DEMO`

## 演示前

1. 运行 `bash scripts/doctor.sh --mode mock --prepare`；
2. 运行 `DEMO_MODE=mock bash scripts/run_demo.sh`；
3. 打开 `http://127.0.0.1:7860`；
4. 确认右上/案件选择器已载入 Golden Case；
5. 不提前批准文书，最终应停在 Human Approval。

## 0:00—0:30｜问题与本地边界

在首屏说明：系统把分散的视频、照片、事故文书和车辆材料还原为同一证据
图谱，分别分析车辆属性、事故责任、赔偿路径和权益期限。核心推理只允许
同机 `127.0.0.1:8000`；当前录屏使用可复现 mock fixture。

点击“案件创建”，展示：

- case_id/thread_id；
- 事故时间、地点、角色、送达日期；
- 合成视频、现场图、认定书/车辆材料；
- SHA256、Evidence ID 和材料状态。

## 0:30—1:15｜执行与恢复

点击“执行进度”：

- 说明 intake → evidence → legal retrieval → vehicle nature → liability
  → rights workflow → verifier → human approval；
- 点击“开始分析”；
- 展示节点从 pending/running 到 succeeded/warning；
- 指出 latest checkpoint、节点耗时和 cache 命中。

若要演示恢复：在 liability 前点击“安全停止”，等待当前节点完成，再点击
“从 checkpoint 恢复”。说明证据 inputs_hash 未变化，因此不会重跑视频。

## 1:15—1:55｜证据时间线

点击“证据时间线”：

- 依次筛选碰撞前、碰撞时、碰撞后；
- 展开一条事实，指出 Fact ID、Evidence ID、帧时间/页码、置信度和状态；
- 点击一个关键帧/原始材料入口；
- 展示 disputed/unverified 不会被伪装成 confirmed。

## 1:55—2:45｜车辆与责任

点击“责任分析”：

- 展示四分类车辆属性及缺失登记/鉴定材料；
- 展示参数逐项比较，但强调“技术超标不自动等于机动车”；
- 展示违法矩阵、原因力矩阵和至少两个责任假设；
- 指出事故责任、民事赔偿路径、保险支付是三个对象；
- 缺保单时保险支付固定为 `insufficient_data`；
- 展开 Fact/Evidence/Law 引用链及 Verifier/Policy Gate warning。

## 2:45—3:30｜权益任务

点击“权益任务”：

- 展示送达日期来源或冲突；
- 展示 deadline、剩余时间和 P0/P1/P2 排序；
- 指出 due_soon/expired；
- 展示补证计划与“补入该证据可能改变什么”的反事实；
- 打开复核申请草稿，展示 document_version、blocking_fields 和不可提交
  原因。

## 3:30—4:00｜人工批准与红线

点击“人工批准”：

- 展示关键事实、责任结论、Gate、风险提示和版本哈希；
- 说明 Gate block 时按钮不可批准；
- 不执行 approve，保留 pending/draft；
- 说明即使批准也只变为 `approved_for_manual_submission`，不会显示
  submitted/sent。

## 4:00—4:20｜报告与价值

点击“报告导出”，生成 Markdown 和 HTML：

- 展示案件摘要、材料、时间线、车辆属性、三对象责任、权益任务、草稿、
  Gate、审批、法律引用、审计摘要和免责声明；
- 指出报告中的 Fact/Evidence/Law ID 可回溯；
- 以“减少无证据结论、错过期限和不合理超赔，同时保留人工决策”收尾。

## 现场故障备用

- UI 仍运行但节点失败：打开执行进度，展示失败原因并点“仅重试失败节点”；
- UI 进程退出：重新执行 `bash scripts/run_demo.sh`，选择 Golden Case，
  从最新 thread_id/checkpoint 恢复；
- 本地 vLLM 不可用：不要改公共 API；切换到明确标注的 mock 演示，并展示
  doctor 的 local endpoint 失败结果；
- 报告导出失败：保留当前 CaseState，修复输出目录权限后重试，不重跑案件。
