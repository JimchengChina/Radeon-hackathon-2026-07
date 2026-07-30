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


def owner_overview_html(case: dict[str, Any], state: dict[str, Any]) -> str:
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
    evidence_items = (
        "".join(f"<li>{escape(item)}</li>" for item in evidence)
        or "<li>分析完成后，将在这里显示最关键的事实。</li>"
    )
    probability_text = (
        f"{probability * 100:.1f}%" if probability is not None else "等待分析"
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


def owner_action_html(case: dict[str, Any], state: dict[str, Any]) -> str:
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
    steps = (
        "".join(f"<li>{escape(str(item))}</li>" for item in actions[:4])
        or "<li>按任务说明准备相关材料，并保留沟通记录。</li>"
    )
    due = _friendly_due(task.get("due_at"))
    priority = PRIORITY_LABELS.get(str(task.get("priority") or ""), "建议处理")
    reason = task.get("objective") or "及时处理有助于保留您的程序权利。"
    return f"""
    <section class="next-action">
      <span class="eyebrow">现在要做什么</span>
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


def owner_appraisal_guidance_html(state: dict[str, Any]) -> str:
    """Explain the correct vehicle-appraisal procedural document."""
    vehicle = state.get("vehicle_nature_result") or state.get(
        "vehicle_classification", {}
    )
    has_appraisal = _has_existing_appraisal(vehicle)
    unknown_parameters = [
        str(item.get("display_name") or item.get("parameter") or "")
        for item in vehicle.get("parameter_comparison", [])
        if item.get("status") in {"unknown", "conflicting"}
    ]
    parameters = unknown_parameters or [
        "最高设计车速及解除限速情况",
        "整车质量",
        "电机额定连续输出功率",
        "蓄电池标称电压",
        "脚踏骑行能力",
        "实车与合格证、CCC的一致性及改装情况",
    ]
    parameter_items = "".join(f"<li>{escape(item)}</li>" for item in parameters[:8])
    if has_appraisal:
        title = "优先准备：《重新检验、鉴定申请书》"
        route = (
            "提交给原办案交管部门。先确认鉴定意见的实际送达日期；"
            "有异议时原则上应在送达之日起三日内提出书面申请。"
        )
        legal = (
            "《道路交通事故处理程序规定》第五十六条、第五十七条："
            "重新鉴定由原办案单位重新委托，并应另行委托鉴定机构。"
        )
        supplement = (
            "如只是原委托事项遗漏，或后来取得新的合格证、CCC、实车检测材料，"
            "可另附《补充鉴定申请书》，请求办案单位审查是否补充委托。"
            "《补充鉴定书》是鉴定机构出具的结果，不是车主提交的申请名称。"
        )
    else:
        title = "优先准备：《车辆属性检验、鉴定申请书》"
        route = (
            "提交给事故承办交管部门，请求其审查车辆属性争议并依法委托具备"
            "相应能力的鉴定机构；车主不在本阶段自行替代办案单位作出委托。"
        )
        legal = (
            "《道路交通事故处理程序规定》第四十九条、第五十四条：需要检验、"
            "鉴定的，由公安机关交通管理部门委托，鉴定意见应载明委托事项、"
            "材料、依据、结论和分析过程。"
        )
        supplement = (
            "如果交管部门已经作出鉴定委托，请先取得委托事项和完整鉴定意见，"
            "再判断是补充鉴定还是重新鉴定。"
        )
    return f"""
    <section class="appraisal-action">
      <span class="eyebrow">车辆属性专项行动</span>
      <h2>{escape(title)}</h2>
      <p>{escape(route)}</p>
      <h3>请把鉴定事项写具体</h3>
      <ul>{parameter_items}</ul>
      <p class="legal-basis">{escape(legal)}</p>
      <p class="supplement-note">{escape(supplement)}</p>
    </section>
    """


def owner_task_rows(case: dict[str, Any], state: dict[str, Any]) -> list[list[Any]]:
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
                "；".join(
                    str(item) for item in task.get("recommended_actions", [])[:3]
                ),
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
    synthetic = str(case.get("metadata", {}).get("location", "")).startswith("合成")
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
    state: dict[str, Any],
    target: str,
    procedure_stage: str = "已收到鉴定意见并有异议",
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
        f"当前材料分析倾向于“{hypothesis or '责任仍需进一步核验'}”"
        f"{probability_text}；两轮车辆方面，{vehicle_label}。"
    )
    if target == "交管部门":
        return _traffic_management_application(
            procedure_stage=procedure_stage,
            case_summary=common,
            missing_text=missing_text,
        )
    if target == "事故相对方":
        return (
            "关于本次交通事故责任沟通：\n\n"
            f"{common}\n\n"
            "我方建议先共同核对行车记录仪原文件、现场图、信号或让行关系，"
            "并等待两轮车辆属性的正式检验、鉴定材料。对于尚未核验的车辆参数"
            "和责任比例，我方暂不作确认。请将您方主张及其对应证据以书面或"
            "可留存方式提供，便于双方和保险理赔人员逐项核对。\n\n"
            "本内容是沟通草稿，请核对事实后由车主本人发送。"
        )
    document_name = _appraisal_document_name(procedure_stage)
    return (
        "请保险理赔员协助办理以下事项：\n\n"
        f"1. 当前责任分析：{common}\n"
        f"2. 协助车主准备{document_name}，核对收件单位、鉴定意见送达日期"
        "和适用期限；\n"
        "3. 整理需鉴定的具体参数：最高设计车速/解除限速、整车质量、"
        "电机功率、电池电压、脚踏能力、实车与合格证及CCC一致性、改装情况；\n"
        "4. 协助调取登记/号牌、完整鉴定意见、鉴定机构和鉴定人资质、"
        "委托事项及检材清单；\n"
        "5. 将本次补件要求、责任意见和下一截止时间写入案件记录。\n\n"
        "请仅协助准备和核对，不代替车主自动对外提交。"
    )


def insurer_summary_html(case: dict[str, Any], state: dict[str, Any]) -> str:
    hypothesis, probability = _top_hypothesis(state)
    metadata = case.get("metadata", {})
    tasks = _active_tasks(state, _task_status_overrides(case))
    urgent = tasks[0].get("title") if tasks else "当前没有待办"
    gate = state.get("policy_gate", {})
    gate_label = {
        "pass": "校验通过",
        "pass_with_warnings": "可继续，但需人工核对",
        "block": "存在阻断项",
    }.get(str(gate.get("decision") or ""), "等待分析")
    probability_text = (
        f"{probability * 100:.1f}%" if probability is not None else "待分析"
    )
    return f"""
    <section class="insurer-summary">
      <span class="eyebrow">保险协作摘要</span>
      <h2>{escape(str(metadata.get("location") or "事故地点待补充"))}</h2>
      <div class="insurer-summary-grid">
        <article><span>当前责任方向</span><strong>{escape(hypothesis or "待分析")}</strong>
          <small>当前材料支持度 {escape(probability_text)}</small></article>
        <article><span>现在协助车主</span><strong>{escape(str(urgent))}</strong>
          <small>先保期限，再完善责任证据</small></article>
        <article><span>系统校验</span><strong>{escape(gate_label)}</strong>
          <small>任何文书仍由人工审核和提交</small></article>
      </div>
    </section>
    """


def insurer_task_rows(case: dict[str, Any], state: dict[str, Any]) -> list[list[Any]]:
    """Return only the three clearest actions an insurer should assist with."""
    rows: list[list[Any]] = []
    for task in _active_tasks(state, _task_status_overrides(case))[:3]:
        actions = task.get("recommended_actions", [])
        rows.append(
            [
                task.get("title", ""),
                _friendly_due(task.get("due_at")),
                "；".join(str(item) for item in actions[:3]),
                _insurer_completion_standard(str(task.get("task_type") or "")),
            ]
        )
    return rows


def insurer_review_html(state: dict[str, Any]) -> str:
    gate = state.get("policy_gate", {})
    approval = state.get("approval_state", {})
    draft = state.get("review_application_draft", {})
    blocking = [
        *gate.get("blocking_issues", []),
        *draft.get("blocking_fields", []),
        *draft.get("not_submittable_reasons", []),
    ]
    blocking_items = (
        "".join(f"<li>{escape(_issue_text(item))}</li>" for item in blocking)
        or "<li>当前没有系统阻断项，仍需人工核对事实、期限和收件单位。</li>"
    )
    state_label = {
        "pending": "等待人工审核",
        "approved": "已批准供人工提交",
        "rejected": "已拒绝",
        "changes_requested": "需要修改",
    }.get(str(approval.get("state") or "pending"), "等待人工审核")
    return f"""
    <section class="insurer-review">
      <span class="eyebrow">文书审核</span>
      <h2>{escape(state_label)}</h2>
      <p>系统不会自动提交；批准仅表示可以由车主或工作人员人工核对后办理。</p>
      <h3>提交前检查</h3>
      <ul>{blocking_items}</ul>
    </section>
    """


def _traffic_management_application(
    *,
    procedure_stage: str,
    case_summary: str,
    missing_text: str,
) -> str:
    title = _appraisal_document_name(procedure_stage)
    if procedure_stage == "交管部门尚未委托鉴定":
        legal_basis = (
            "依据《道路交通事故处理程序规定》第四十九条、第五十四条，"
            "请求贵单位审查车辆属性争议并依法委托具备相应能力的鉴定机构。"
        )
        request = (
            "对涉案两轮车辆是否符合事故发生时有效的电动自行车强制性国家标准、"
            "是否存在解除限速或其他改装，以及车辆属性相关技术事实进行检验、鉴定。"
        )
    elif procedure_stage == "原鉴定遗漏事项或取得新材料":
        legal_basis = (
            "原委托鉴定事项存在遗漏或现已取得新的鉴定材料，现请求贵单位"
            "审查是否补充委托鉴定；如依法应按重新鉴定程序办理，请同时告知"
            "申请期限和办理方式。"
        )
        request = (
            "将原鉴定未覆盖的车辆参数、实车改装状态及新取得的合格证、CCC、"
            "登记材料纳入补充鉴定范围，并出具完整书面意见。"
        )
    elif procedure_stage == "已进入法院诉讼":
        title = "《鉴定申请书》（提交受理法院）"
        legal_basis = (
            "依据《最高人民法院关于民事诉讼证据的若干规定》第三十条至"
            "第三十二条，请求人民法院在指定期间内审查鉴定申请并依法确定鉴定人。"
        )
        request = (
            "对涉案两轮车辆的技术参数、产品一致性、改装情况及与车辆属性判断"
            "相关的专门性事实进行鉴定。"
        )
    else:
        legal_basis = (
            "依据《道路交通事故处理程序规定》第五十六条、第五十七条，"
            "本人在鉴定意见送达之日起三日内提出书面异议，请求原办案单位"
            "另行委托鉴定机构重新检验、鉴定。"
        )
        request = (
            "暂缓直接采信原鉴定意见，另行委托机构对遗漏或依据不足的车辆参数、"
            "实车状态和产品一致性重新检验、鉴定。"
        )
    gap = f"\n现有材料缺口：{missing_text}" if missing_text else ""
    return (
        f"{title}\n\n"
        "申请人：________\n事故编号：________\n"
        "收件单位：________公安机关交通管理部门/人民法院\n\n"
        f"一、案件与争议概述\n{case_summary}{gap}\n\n"
        f"二、请求事项\n{request}\n\n"
        "三、建议明确写入委托书的鉴定事项\n"
        "1. 最高设计车速、超过25km/h时电机是否停止动力输出及解除限速情况；\n"
        "2. 整车质量、电机额定连续输出功率、蓄电池标称电压；\n"
        "3. 脚踏骑行能力、车辆外形尺寸及事故发生时的实车状态；\n"
        "4. 实车与产品合格证、CCC车型的一致性；\n"
        "5. 是否更换控制器、电池或实施其他影响车辆性能的改装；\n"
        "6. 鉴定所依据的标准版本、检材、测试方法、原始数据和分析过程。\n\n"
        f"四、法律与程序依据\n{legal_basis}\n\n"
        "五、附件\n车辆照片、登记/号牌材料、合格证/CCC、原鉴定意见及"
        "送达凭证、新取得的检测或维修材料（按实际具备情况列明）。\n\n"
        "申请人签名：________    日期：________\n\n"
        "提示：请先核对事故阶段、送达日期、承办单位和属地要求；本草稿不会自动提交。"
    )


def _appraisal_document_name(procedure_stage: str) -> str:
    if procedure_stage == "交管部门尚未委托鉴定":
        return "《车辆属性检验、鉴定申请书》"
    if procedure_stage == "原鉴定遗漏事项或取得新材料":
        return "《补充鉴定申请书》"
    if procedure_stage == "已进入法院诉讼":
        return "《鉴定申请书》（提交受理法院）"
    return "《重新检验、鉴定申请书》"


def _has_existing_appraisal(vehicle: dict[str, Any]) -> bool:
    return any(
        factor.get("fact_ids") or factor.get("evidence_ids")
        for factor in vehicle.get("appraisal_factors", [])
        if isinstance(factor, dict)
    )


def _issue_text(value: Any) -> str:
    if isinstance(value, dict):
        return str(
            value.get("message")
            or value.get("required_action")
            or value.get("code")
            or value
        )
    return str(value)


def _insurer_completion_standard(task_type: str) -> str:
    return {
        "prepare_accident_review": "送达日期已核对，申请草稿已交车主确认",
        "appraisal_objection_or_reappraisal": "送达凭证、异议理由和鉴定事项齐全",
        "preserve_dashcam_original": "原文件、原设备或存储卡及哈希记录齐全",
        "request_case_file_copy": "申请范围和交管部门收件记录已保存",
        "verify_vehicle_nature": "申请书、车辆参数清单和现有证明材料齐全",
        "collect_scene_and_cctv": "保存或调取申请及其回执已留存",
    }.get(task_type, "材料和沟通结果已写入案件记录")


def _case_status(state: dict[str, Any]) -> tuple[str, str]:
    if not state:
        return "等待开始分析", "材料已保存后，点击“开始事故分析”即可继续。"
    current = str(state.get("current_node") or "")
    if state.get("errors"):
        return (
            "需要恢复分析",
            "已完成的结果会保留，可在专业工作台中查看失败原因并恢复。",
        )
    if current == "human_approval":
        return (
            "分析完成，等待您确认下一步",
            "责任方案和维权任务已生成，请先处理最紧急的行动。",
        )
    progress = float(state.get("progress") or 0)
    return (
        f"正在分析（{progress * 100:.0f}%）",
        "系统正在整理证据、责任方案和维权期限。",
    )


def _top_hypothesis(state: dict[str, Any]) -> tuple[str | None, float | None]:
    probabilities = state.get("responsibility_probabilities", {})
    if not probabilities:
        return None, None
    label, value = max(probabilities.items(), key=lambda item: float(item[1]))
    return str(label), float(value)


def _plain_evidence(case: dict[str, Any], *, limit: int) -> list[str]:
    preferred = [
        item
        for item in case.get("facts", [])
        if str(_enum_value(item.get("status"))) in {"verified", "confirmed"}
    ]
    if not preferred:
        preferred = list(case.get("facts", []))
    preferred.sort(key=lambda item: float(item.get("confidence") or 0), reverse=True)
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
