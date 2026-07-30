from __future__ import annotations

from app.ui.owner_view_models import (
    owner_action_html,
    owner_communication_script,
    owner_material_rows,
    owner_overview_html,
    owner_task_choices,
    owner_task_rows,
)


def test_owner_overview_translates_case_state_without_internal_ids(
    golden_ui_runtime,
):
    case = golden_ui_runtime.cases.export_case(golden_ui_runtime.case_id)

    rendered = owner_overview_html(case, golden_ui_runtime.state)

    assert "合成路口 · Golden Demo" in rendered
    assert "两轮车辆主要责任、机动车次要责任" in rendered
    assert "88.6%" in rendered
    assert "当前材料倾向认定为非机动车" in rendered
    assert "FACT-" not in rendered
    assert "NODE-" not in rendered
    assert "LAW-" not in rendered
    assert "inputs_hash" not in rendered


def test_owner_action_prioritizes_deadline_and_plain_steps(
    golden_ui_runtime,
):
    case = golden_ui_runtime.cases.export_case(golden_ui_runtime.case_id)

    rendered = owner_action_html(case, golden_ui_runtime.state)
    rows = owner_task_rows(case, golden_ui_runtime.state)

    assert "优先处理" in rendered
    assert "准备道路交通事故认定复核材料" in rendered
    assert rows[0][0] == "优先处理"
    assert rows[0][2] == "准备道路交通事故认定复核材料"
    assert all("TASK-" not in str(cell) for row in rows for cell in row)


def test_owner_task_completion_is_an_audited_overlay(
    golden_ui_runtime,
):
    state = golden_ui_runtime.state
    case_id = golden_ui_runtime.case_id
    first_task_id = state["rights_tasks"][0]["task_id"]

    golden_ui_runtime.cases.record_owner_task_status(
        case_id,
        first_task_id,
        status="completed",
    )
    case = golden_ui_runtime.cases.export_case(case_id)
    rows = owner_task_rows(case, state)
    choices = owner_task_choices(state, case)

    completed = next(
        row for row in rows if row[2] == state["rights_tasks"][0]["title"]
    )
    assert completed[1] == "已完成"
    assert first_task_id not in {value for _, value in choices}
    assert any(
        event["event_type"] == "owner_task_status_updated"
        for event in case["audit_events"]
    )


def test_owner_materials_show_collaboration_provider(
    golden_ui_runtime,
):
    case_id = golden_ui_runtime.case_id
    source_id = golden_ui_runtime.cases.sources(case_id)[0].source_id
    golden_ui_runtime.cases.record_collaboration_materials(
        case_id,
        [source_id],
        provider="保险公司补充",
    )

    rows = owner_material_rows(
        golden_ui_runtime.cases.export_case(case_id)
    )

    matching = next(row for row in rows if row[2] == "保险公司补充")
    assert matching[0]
    assert len(matching) == 4
    categories = {row[1] for row in rows}
    assert "车辆技术参数" in categories
    assert "医疗材料" in categories


def test_communication_script_is_grounded_and_never_claims_submission(
    golden_ui_runtime,
):
    rendered = owner_communication_script(
        golden_ui_runtime.state, "交管部门"
    )

    assert "两轮车辆主要责任、机动车次要责任" in rendered
    assert "查阅、复制事故案卷材料" in rendered
    assert "由本人发送" in rendered
    assert "已提交" not in rendered
