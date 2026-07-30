from __future__ import annotations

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
    assert loaded[-1] == "已加载 `CASE-GOLDEN-DEMO`。"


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


def _open_file_descriptor_count() -> int:
    descriptor_root = Path("/proc/self/fd")
    if not descriptor_root.exists():
        descriptor_root = Path("/dev/fd")
    return len(list(descriptor_root.iterdir()))
