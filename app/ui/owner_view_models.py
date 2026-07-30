"""Vehicle-owner-facing view models.

These functions deliberately translate the shared CaseState into plain
language.  Internal identifiers remain available in the professional
workbench, but are not exposed in the owner's default journey.
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")

VEHICLE_LABELS = {
    "non_motor_vehicle": "当前材料倾向认定为非机动车",
    "suspected_motor_vehicle": "车辆属性仍有争议",
    "motor_vehicle": "当前材料倾向认定为机动车",
    "insufficient_evidence": "材料不足，暂不能判断车辆属性",
    "unknown": "材料不足，暂不能判断车辆属性",
}

PRIORITY_RANK = {
    "critical": 0,
    "high": 1,
    "P0": 0,
    "medium": 2,
    "P1": 2,
    "low": 3,
    "P2": 3,
}

PRIORITY_LABELS = {
    "critical": "立即处理",
    "high": "优先处理",
    "P0": "优先处理",
    "medium": "建议处理",
    "P1": "建议处理",
    "low": "后续处理",
    "P2": "后续处理",
}

TASK_STATUS_LABELS = {
    "draft": "待处理",
    "pending": "待处理",
    "in_progress": "处理中",
    "completed": "已完成",
    "dismissed": "已跳过",
}

RESPONSIBLE_LABELS = {
    "vehicle_owner": "车主",
    "case_handler": "车主 + 保险理赔员",
    "claim_handler": "保险理赔员",
    "vehicle_nature_reviewer": "保险理赔员 + 专业人员",
    "insured_or_claim_handler": "车主 + 保险理赔员",
}

MATERIAL_ROLE_LABELS = {
    "accident_determination": "事故认定书",
    "delivery_information": "送达材料",
    "dashcam_video": "行车记录仪",
    "scene_photo": "现场照片",
    "road_signal_evidence": "道路信号 / 监控材料",
    "vehicle_document": "车辆材料",
    "vehicle_registration": "车辆登记 / 号牌",
    "vehicle_certificate_ccc": "合格证 / CCC",
    "vehicle_technical_parameters": "车辆技术参数",
    "appraisal_report": "鉴定报告",
    "inquiry_record": "询问笔录",
    "medical_record": "医疗材料",
    "repair_record": "维修材料",
    "insurance_policy": "保险材料",
    "other": "其他材料",
}


def owner_overview_html(
    case: dict[str, Any], state: dict[str, Any]
) -> str:
    metadata = case.get("metadata", {})
    location = metadata.get("location") or "地点待补充"
    accident_time = _friendly_datetime(metadata.get("accident_time"))
    status, status_hint = _case_status(state)
    hypothesis, probability = _top_hypothesis(state)
    vehicle = state.get("vehicle_nature_result") or state.get(
        "vehicle_classification", {}
    )
    vehicle_label = VEHICLE_LABELS.get(
        str(vehicle.get("classification") or "unknown"),
        "车辆属性仍需核验",
    )
    next_deadline = _next_deadline(state)
    deadline_text = (
        f"{next_deadline['matter']} · {next_deadline['due']}"
        if next_deadline
        else "当前没有已确认的临近期限"
    )
    evidence = _plain_evidence(case, limit=3)
    evidence_items = "".join(
        f"<li>{escape(item)}</li>" for item in evidence
    ) or "<li>分析完成后，将在这里显示最关键的事实。</li>"
    probability_text = (
        f"{probability * 100:.1f}%"
        if probability is not None
        else "等待分析"
    )
    responsibility_text = hypothesis or "等待分析责任方案"
    return f"""
    <section class="owner-overview">
      <div class="owner-status">
        <span class="eyebrow">当前进展</span>
        <h2>{escape(status)}</h2>
        <p>{escape(status_hint)}</p>
      </div>
      <div class="owner-summary-grid">
        <article><span>事故</span><strong>{escape(location)}</strong>
          <small>{escape(accident_time)}</small></article>
        <article><span>当前责任判断</span><strong>{escape(responsibility_text)}</strong>
          <small>当前方案支持度 {escape(probability_text)}，不是最终认定</small></article>
        <article><span>两轮车辆属性</span><strong>{escape(vehicle_label)}</strong>
          <small>以登记、鉴定、车辆参数和属地规则综合核验</small></article>
        <article><span>最近期限</span><strong>{escape(deadline_text)}</strong>
          <small>请以承办机关实际受理时间为准</small></article>
      </div>
      <div class="owner-evidence">
        <h3>为什么这样判断</h3>
        <ul>{evidence_items}</ul>
      </div>
    </section>
    """


def owner_action_html(
    case: dict[str, Any], state: dict[str, Any]
) -> str:
    tasks = _active_tasks(state, _task_status_overrides(case))
    if not tasks:
        if not state:
            return """
            <section class="next-action empty">
              <span class="eyebrow">现在要做什么</span>
              <h2>先开始事故分析</h2>
              <p>系统会检查材料、责任方案和法定期限，然后只把最重要的下一步交给您。</p>
            </section>
            """
        return """
        <section class="next-action done">
          <span class="eyebrow">现在要做什么</span>
          <h2>当前没有待办事项</h2>
          <p>请留意保险理赔员补件提醒；任何对外文书仍需您本人确认后手工提交。</p>
        </section>
        """
    task = tasks[0]
    actions = task.get("recommended_actions", [])
    steps = "".join(
        f"<li>{escape(str(item))}</li>" for item in actions[:4]
    ) or "<li>按任务说明准备相关材料，并保留沟通记录。</li>"
    due = _friendly_due(task.get("due_at"))
    priority = PRIORITY_LABELS.get(
        str(task.get("priority") or ""), "建议处理"
    )
    reason = task.get("objective") or "及时处理有助于保留您的程序权利。"
    return f"""
    <section class="next-action">
      <div>
        <span class="priority-pill">{escape(priority)}</span>
        <span class="due-pill">{escape(due)}</span>
      </div>
      <h2>{escape(str(task.get("title") or "处理下一项权益任务"))}</h2>
      <p class="action-reason">{escape(str(reason))}</p>
      <ol>{steps}</ol>
      <p class="action-note">系统只提供行动辅助，不会替您自动向交管部门、事故相对方或其他机构发送任何内容。</p>
    </section>
    """


def owner_task_rows(
    case: dict[str, Any], state: dict[str, Any]
) -> list[list[Any]]:
    status_overrides = _task_status_overrides(case)
    rows: list[list[Any]] = []
    for task in sorted(
        state.get("rights_tasks", []),
        key=lambda item: (
            PRIORITY_RANK.get(item.get("priority"), 9),
            item.get("due_at") or "9999",
        ),
    ):
        task_id = str(task.get("task_id") or "")
        status = status_overrides.get(task_id, task.get("status", "draft"))
        rows.append(
            [
                PRIORITY_LABELS.get(task.get("priority"), "建议处理"),
                TASK_STATUS_LABELS.get(status, str(status)),
                task.get("title", ""),
                _friendly_due(task.get("due_at")),
                task.get("objective", ""),
                "；".join(str(item) for item in task.get("recommended_actions", [])[:3]),
                RESPONSIBLE_LABELS.get(
                    task.get("responsible_role"),
                    "车主 + 保险理赔员",
                ),
            ]
        )
    return rows


def owner_task_choices(
    state: dict[str, Any], case: dict[str, Any] | None = None
) -> list[tuple[str, str]]:
    return [
        (str(task.get("title") or "未命名任务"), str(task.get("task_id")))
        for task in _active_tasks(
            state,
            _task_status_overrides(case or {}),
        )
        if task.get("task_id")
    ]


def owner_material_rows(case: dict[str, Any]) -> list[list[Any]]:
    providers: dict[str, str] = {}
    for event in case.get("audit_events", []):
        if event.get("event_type") != "collaboration_material_added":
            continue
        payload = event.get("payload", {})
        provider = str(payload.get("provider") or "提供方待确认")
        for source_id in payload.get("source_ids", []):
            providers[str(source_id)] = provider
    synthetic = str(case.get("metadata", {}).get("location", "")).startswith(
        "合成"
    )
    rows: list[list[Any]] = []
    for source in case.get("sources", []):
        source_id = str(source.get("source_id") or "")
        raw_status = str(_enum_value(source.get("status") or ""))
        status = {
            "registered": "待处理",
            "processing": "整理中",
            "parsed": "已整理",
            "failed": "处理失败",
        }.get(raw_status, raw_status or "已接收")
        rows.append(
            [
                source.get("original_name", ""),
                MATERIAL_ROLE_LABELS.get(
                    str(_enum_value(source.get("role") or "other")),
                    str(_enum_value(source.get("role") or "其他材料")),
                ),
                providers.get(
                    source_id,
                    "合成演示材料" if synthetic else "提供方待确认",
                ),
                status,
            ]
        )
    return rows


def owner_communication_script(
    state: dict[str, Any], target: str
) -> str:
    hypothesis, probability = _top_hypothesis(state)
    vehicle = state.get("vehicle_nature_result") or state.get(
        "vehicle_classification", {}
    )
    vehicle_label = VEHICLE_LABELS.get(
        str(vehicle.get("classification") or "unknown"),
        "车辆属性仍需进一步核验",
    )
    probability_text = (
        f"（当前材料支持度约 {probability * 100:.1f}%）"
        if probability is not None
        else ""
    )
    missing = vehicle.get("missing_evidence", [])
    missing_text = ""
    if missing:
        first = missing[0]
        if isinstance(first, dict):
            missing_text = str(first.get("reason") or first.get("category") or "")
        else:
            missing_text = str(first)
    common = (
        f"我已重新核对现有事故材料。当前分析倾向于“{hypothesis or '责任仍需进一步核验'}”"
        f"{probability_text}；两轮车辆方面，{vehicle_label}。"
    )
    if target == "交管部门":
        request = (
            "为准确核实事故成因和责任，请依法告知我查阅、复制事故案卷材料的办理方式，"
            "并重点核对车辆登记/鉴定依据、现场轨迹、信号或让行关系。"
        )
    elif target == "事故相对方":
        request = (
            "为避免争议扩大，希望双方以原始视频、现场记录和正式鉴定材料为依据沟通。"
            "在责任尚未最终明确前，我不会对未经核验的事实作确认。"
        )
    else:
        request = (
            "请理赔员协助核对目前缺失材料、程序期限和责任分析，"
            "并明确哪些材料可由保险公司协助调取或整理。"
        )
    gap = f" 当前还需补充核验：{missing_text}" if missing_text else ""
    return (
        f"{common}\n\n{request}{gap}\n\n"
        "请将本次沟通的日期、接收人和答复要点一并记录。以上内容是沟通草稿，"
        "请根据实际情况核对后由本人发送。"
    )


def _case_status(state: dict[str, Any]) -> tuple[str, str]:
    if not state:
        return "等待开始分析", "材料已保存后，点击“开始事故分析”即可继续。"
    current = str(state.get("current_node") or "")
    if state.get("errors"):
        return "需要恢复分析", "已完成的结果会保留，可在专业工作台中查看失败原因并恢复。"
    if current == "human_approval":
        return "分析完成，等待您确认下一步", "责任方案和维权任务已生成，请先处理最紧急的行动。"
    progress = float(state.get("progress") or 0)
    return f"正在分析（{progress * 100:.0f}%）", "系统正在整理证据、责任方案和维权期限。"


def _top_hypothesis(
    state: dict[str, Any]
) -> tuple[str | None, float | None]:
    probabilities = state.get("responsibility_probabilities", {})
    if not probabilities:
        return None, None
    label, value = max(
        probabilities.items(), key=lambda item: float(item[1])
    )
    return str(label), float(value)


def _plain_evidence(case: dict[str, Any], *, limit: int) -> list[str]:
    preferred = [
        item
        for item in case.get("facts", [])
        if str(_enum_value(item.get("status"))) in {"verified", "confirmed"}
    ]
    if not preferred:
        preferred = list(case.get("facts", []))
    preferred.sort(
        key=lambda item: float(item.get("confidence") or 0), reverse=True
    )
    result: list[str] = []
    for item in preferred:
        statement = str(item.get("statement") or "").strip()
        if statement and statement not in result:
            result.append(statement)
        if len(result) >= limit:
            break
    return result


def _active_tasks(
    state: dict[str, Any],
    status_overrides: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    overrides = status_overrides or {}
    return sorted(
        [
            item
            for item in state.get("rights_tasks", [])
            if overrides.get(
                str(item.get("task_id") or ""),
                item.get("status"),
            )
            not in {"completed", "dismissed"}
        ],
        key=lambda item: (
            PRIORITY_RANK.get(item.get("priority"), 9),
            item.get("due_at") or "9999",
        ),
    )


def _task_status_overrides(case: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for event in case.get("audit_events", []):
        if event.get("event_type") != "owner_task_status_updated":
            continue
        payload = event.get("payload", {})
        task_id = payload.get("task_id")
        if task_id:
            result[str(task_id)] = str(payload.get("status") or "completed")
    return result


def _next_deadline(state: dict[str, Any]) -> dict[str, str] | None:
    deadlines = sorted(
        [
            item
            for item in state.get("deadlines", [])
            if item.get("status") not in {"completed", "cancelled"}
        ],
        key=lambda item: item.get("due_at") or "9999",
    )
    if not deadlines:
        return None
    item = deadlines[0]
    matter = {
        "accident_determination_review": "事故认定复核",
        "appraisal_review": "鉴定异议",
    }.get(str(item.get("matter_type")), "权益事项")
    return {"matter": matter, "due": _friendly_due(item.get("due_at"))}


def _friendly_datetime(value: Any) -> str:
    if not value:
        return "时间待补充"
    try:
        dt = datetime.fromisoformat(str(value))
        return dt.astimezone(SHANGHAI).strftime("%Y年%m月%d日 %H:%M")
    except ValueError:
        return str(value)


def _friendly_due(value: Any) -> str:
    if not value:
        return "暂无明确期限"
    try:
        due = datetime.fromisoformat(str(value))
        if due.tzinfo is None:
            due = due.replace(tzinfo=SHANGHAI)
        due = due.astimezone(SHANGHAI)
        now = datetime.now(SHANGHAI)
        if due < now:
            prefix = "已到期 · "
        elif (due - now).total_seconds() <= 72 * 3600:
            prefix = "即将到期 · "
        else:
            prefix = ""
        return f"{prefix}{due:%m月%d日 %H:%M}"
    except ValueError:
        return str(value)


def _enum_value(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value
