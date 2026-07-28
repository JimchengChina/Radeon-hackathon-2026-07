from __future__ import annotations

from pathlib import Path

import pytest

from app.evidence.workspace import CaseWorkspace
from app.rag.corpus import LegalCorpusStore, load_manifest
from app.rag.embeddings import HashEmbeddingProvider
from app.rag.index import LegalVectorIndex
from app.rag.reranker import HeuristicReranker
from app.rag.retrieval import HybridLegalRetriever
from app.schemas.evidence import EvidenceNode, Fact, FactStatus, SourceRole


@pytest.fixture
def legal_retriever(tmp_path: Path):
    documents, chunks = load_manifest("data/laws/source_manifest.json")
    corpus = LegalCorpusStore(tmp_path / "legal.sqlite3")
    corpus.replace(documents, chunks)
    index = LegalVectorIndex(
        tmp_path / "qdrant", HashEmbeddingProvider(dimension=128)
    )
    index.rebuild(chunks)
    retriever = HybridLegalRetriever(
        corpus,
        index,
        reranker=HeuristicReranker("test fallback"),
    )
    try:
        yield retriever
    finally:
        retriever.close()


@pytest.fixture
def demo_case(tmp_path: Path):
    case_id = "CASE-TEST-ORCHESTRATOR"
    workspace = CaseWorkspace(tmp_path / "cases")
    workspace.create_case(case_id)
    fixture = tmp_path / "synthetic.pdf"
    fixture.write_bytes(b"%PDF-1.4\n% synthetic test fixture\n%%EOF\n")
    source = workspace.ingest_file(
        case_id,
        fixture,
        role=SourceRole.ACCIDENT_DETERMINATION,
    )
    node_id = "NODE-TEST-001"
    store = workspace.store(case_id)
    store.add_node(
        EvidenceNode(
            node_id=node_id,
            case_id=case_id,
            source_id=source.source_id,
            node_type="document_text",
            locator={"page": 1},
            content="合成测试材料",
            extraction_method="test_fixture",
        )
    )
    rows = (
        ("FACT-TEST-001", "事故认定书送达日期为2026-07-28", "事故认定书", "送达日期", "2026-07-28"),
        ("FACT-TEST-002", "两轮车辆登记类型为电动自行车", "两轮车辆", "登记类型", "电动自行车"),
        ("FACT-TEST-003", "两轮车辆最高设计时速为30 km/h", "两轮车辆", "最高设计时速", "30 km/h"),
        ("FACT-TEST-004", "两轮车辆在机动车道逆行", "两轮车辆", "行驶行为", "机动车道逆行"),
        ("FACT-TEST-005", "机动车驾驶人在碰撞前未充分观察", "机动车驾驶人", "驾驶行为", "未充分观察"),
    )
    for fact_id, statement, subject, predicate, value in rows:
        store.add_fact(
            Fact(
                fact_id=fact_id,
                case_id=case_id,
                statement=statement,
                subject=subject,
                predicate=predicate,
                value=value,
                source_node_ids=(node_id,),
                confidence=0.95,
                status=FactStatus.VERIFIED,
                extraction_method="test_fixture",
            )
        )
    return workspace, case_id
