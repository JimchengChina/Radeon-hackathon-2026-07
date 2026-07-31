from __future__ import annotations

import re
from pathlib import Path

from app.services.case_service import CaseService
from app.ui.gradio_app import GradioController


def test_load_case_populates_metadata_fields(golden_ui_runtime):
    controller = GradioController(
        golden_ui_runtime.cases,
        golden_ui_runtime.workflows,
        golden_ui_runtime.reports,
    )

    loaded = controller.load_case(golden_ui_runtime.case_id, "mock")

    assert loaded[0] == "CASE-GOLDEN-DEMO"
    assert loaded[2] == "2026-07-20T08:30:00+08:00"
    assert loaded[3] == "合成路口 · Golden Demo"
    assert loaded[4] == "CN"
    assert loaded[5] == "insured_driver"
    assert loaded[6] == "2026-07-28"
    assert "分析完成" in loaded[7]
    assert "现在要做什么" in loaded[8]
    assert "车辆属性专项行动" in loaded[9]
    assert loaded[10]
    assert loaded[12]
    assert "保险协作摘要" in loaded[13]
    assert loaded[14]
    assert "文书审核" in loaded[16]
    assert loaded[-1] == "当前事故已恢复。"


def test_repeated_case_listing_does_not_leak_file_descriptors(tmp_path):
    service = CaseService(tmp_path / "cases")
    for index in range(6):
        service.create_case(
            case_id=f"CASE-FD-{index}",
            location=f"测试路口 {index}",
        )

    before = _open_file_descriptor_count()
    for _ in range(40):
        summaries = service.list_cases()
        assert len(summaries) == 6
    after = _open_file_descriptor_count()

    assert after <= before + 4


def test_collaboration_material_click_without_file_is_a_safe_noop(
    golden_ui_runtime,
):
    controller = GradioController(
        golden_ui_runtime.cases,
        golden_ui_runtime.workflows,
        golden_ui_runtime.reports,
    )

    owner_rows, insurer_rows, source_rows, notice = controller.add_collaboration_files(
        golden_ui_runtime.case_id,
        None,
        "other",
        "保险公司补充",
    )

    assert owner_rows
    assert owner_rows == insurer_rows
    assert source_rows
    assert "现有事故材料保持不变" in notice


def test_insurer_can_add_material_through_shared_case_service(
    golden_ui_runtime,
    tmp_path,
):
    controller = GradioController(
        golden_ui_runtime.cases,
        golden_ui_runtime.workflows,
        golden_ui_runtime.reports,
    )
    supplement = tmp_path / "保险公司补充材料.pdf"
    supplement.write_bytes(b"%PDF-1.4\n% synthetic insurer supplement\n%%EOF\n")

    owner_rows, insurer_rows, source_rows, notice = controller.add_collaboration_files(
        golden_ui_runtime.case_id,
        [str(supplement)],
        "insurance_policy",
        "保险公司补充",
    )

    assert owner_rows == insurer_rows
    assert any(
        row[0] == supplement.name and row[2] == "保险公司补充" for row in owner_rows
    )
    assert any(row[1] == supplement.name for row in source_rows)
    assert "已接收 1 份保险公司补充材料" in notice


def test_communication_button_returns_document_and_visible_generation_status(
    golden_ui_runtime,
):
    controller = GradioController(
        golden_ui_runtime.cases,
        golden_ui_runtime.workflows,
        golden_ui_runtime.reports,
    )

    document, status = controller.generate_communication(
        "交管部门",
        "已进入法院诉讼",
        golden_ui_runtime.state,
    )

    assert "《司法鉴定申请书》（提交受理法院）" in document
    assert "已生成" in status
    assert "交管部门" in status
    assert "已进入法院诉讼" in status
    assert re.search(r"生成时间：`\d{4}-\d{2}-\d{2}T", status)
    assert "系统不会自动发送" in status


def test_changing_communication_conditions_clears_stale_document():
    document, status = GradioController.mark_communication_stale(
        "交管部门",
        "原鉴定遗漏事项或取得新材料",
    )

    assert document == ""
    assert "原文书已清空" in status
    assert "生成可用文书" in status
    assert "原鉴定遗漏事项或取得新材料" in status


def _open_file_descriptor_count() -> int:
    descriptor_root = Path("/proc/self/fd")
    if not descriptor_root.exists():
        descriptor_root = Path("/dev/fd")
    return len(list(descriptor_root.iterdir()))
