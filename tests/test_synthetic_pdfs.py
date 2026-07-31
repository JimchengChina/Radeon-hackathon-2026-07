from __future__ import annotations

from app.demo.business_cases import (
    is_complete_synthetic_pdf,
    repair_experience_case_pdfs,
    seed_experience_case,
    synthetic_pdf_bytes,
)
from app.evidence.workspace import CaseWorkspace
from app.schemas.evidence import SourceRole


def test_generated_synthetic_pdf_has_complete_cross_reference_structure():
    content = synthetic_pdf_bytes(
        "demo_a",
        SourceRole.ACCIDENT_DETERMINATION,
        1,
    )

    assert is_complete_synthetic_pdf(content)
    assert len(content) > 1_000
    assert b"/Type /Page" in content
    assert b"SYNTHETIC DEMO MATERIAL" in content


def test_every_experience_source_is_a_complete_pdf(tmp_path):
    workspace = CaseWorkspace(tmp_path / "cases")
    case_id, scenario = seed_experience_case(workspace, "demo_c")

    sources = workspace.store(case_id).list_sources(case_id)

    assert len(sources) == len(scenario.roles)
    assert all(
        is_complete_synthetic_pdf(workspace.resolve_source(source).read_bytes())
        for source in sources
    )


def test_legacy_placeholder_pdf_is_repaired_with_audit_trail(tmp_path):
    workspace = CaseWorkspace(tmp_path / "cases")
    case_id, _ = seed_experience_case(workspace, "demo_b")
    source = workspace.store(case_id).list_sources(case_id)[0]
    path = workspace.resolve_source(source)
    path.write_bytes(b"%PDF-1.4\n% legacy placeholder\n%%EOF\n")

    repaired = repair_experience_case_pdfs(workspace, case_id, "demo_b")
    refreshed = workspace.store(case_id).get_source(source.source_id)

    assert repaired == 1
    assert is_complete_synthetic_pdf(workspace.resolve_source(refreshed).read_bytes())
    assert any(
        event["event_type"] == "synthetic_pdf_repaired"
        for event in workspace.store(case_id).list_audit_events(case_id)
    )
