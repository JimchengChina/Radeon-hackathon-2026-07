"""Fail-closed policy checks before the human approval node."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.evidence.workspace import CaseWorkspace
from app.memory.protected_fields import assert_protected_fields_preserved
from app.rag.corpus import LegalCorpusStore
from app.schemas.legal import LegalCitation


DETERMINISTIC_MARKERS = ("必然", "保证胜诉", "一定属于机动车", "已提交", "已发送")


class CaseVerifier:
    def __init__(
        self,
        workspace: CaseWorkspace,
        corpus: LegalCorpusStore,
        *,
        as_of: date | None = None,
    ):
        self.workspace = workspace
        self.corpus = corpus
        self.as_of = as_of or date.today()

    def verify(self, state: dict[str, Any]) -> dict[str, Any]:
        case_id = state["case_id"]
        evidence = self.workspace.store(case_id).export_case(case_id)
        valid_evidence_ids = {
            item["source_id"] for item in evidence["sources"]
        } | {item["node_id"] for item in evidence["evidence_nodes"]}
        valid_fact_ids = {item["fact_id"] for item in evidence["facts"]}
        checks: dict[str, dict[str, Any]] = {}
        referenced_evidence = {
            value
            for hypothesis in state.get("liability_hypotheses", [])
            for value in hypothesis.get("evidence_ids", [])
        }
        missing_evidence = sorted(referenced_evidence - valid_evidence_ids)
        checks["evidence_ids"] = {
            "passed": not missing_evidence,
            "missing": missing_evidence,
        }

        citations: list[LegalCitation] = []
        citation_errors: list[str] = []
        for payload in state.get("legal_citations", []):
            try:
                citation = LegalCitation.model_validate(payload)
                indexed = self.corpus.get_chunk(citation.source_id)
                if indexed.content_hash == "":
                    raise ValueError("empty indexed hash")
                if not citation.is_applicable(self.as_of):
                    raise ValueError("citation is expired or not effective as of run date")
                citations.append(citation)
            except Exception as exc:
                citation_errors.append(f"{payload.get('source_id', '?')}: {exc}")
        checks["legal_citations"] = {
            "passed": bool(citations) and not citation_errors,
            "errors": citation_errors,
            "count": len(citations),
        }

        vehicle = state.get("vehicle_classification", {})
        hypotheses = state.get("liability_hypotheses", [])
        regimes = {
            item.get("compensation_regime") for item in hypotheses if item
        }
        vehicle_conflict = (
            vehicle.get("classification") == "non_motor_vehicle"
            and "motor_vehicle_between_motor_vehicles" in regimes
        ) or (
            vehicle.get("classification") == "motor_vehicle"
            and "motor_vehicle_vs_non_motor_vehicle" in regimes
        )
        checks["vehicle_compensation_consistency"] = {
            "passed": not vehicle_conflict,
            "classification": vehicle.get("classification"),
            "regimes": sorted(value for value in regimes if value),
        }

        unsupported = []
        for hypothesis in hypotheses:
            if hypothesis.get("certainty") == "deterministic" and not (
                hypothesis.get("evidence_ids") and hypothesis.get("citation_ids")
            ):
                unsupported.append(hypothesis.get("label", "unnamed"))
        checks["fact_compatibility"] = {
            "passed": not unsupported and (bool(valid_fact_ids) or not hypotheses),
            "unsupported": unsupported,
            "available_fact_count": len(valid_fact_ids),
        }

        rendered = str(state)
        risky = [marker for marker in DETERMINISTIC_MARKERS if marker in rendered]
        checks["no_unsupported_determinism"] = {
            "passed": not risky,
            "markers": risky,
        }
        try:
            protected = state.get("case_capsule", {})
            envelope = {
                "case_capsule": protected,
                "node_results": state.get("node_results", {}),
            }
            assert_protected_fields_preserved(envelope, envelope)
            protected_ok = bool(state.get("protected_fields_valid"))
            protected_error = (
                "" if protected_ok else "No successful protected-field context audit."
            )
        except Exception as exc:
            protected_ok = False
            protected_error = str(exc)
        checks["protected_fields"] = {
            "passed": protected_ok,
            "error": protected_error,
        }
        passed = all(item["passed"] for item in checks.values())
        return {
            "passed": passed,
            "checks": checks,
            "blocking_reasons": [
                name for name, result in checks.items() if not result["passed"]
            ],
        }
