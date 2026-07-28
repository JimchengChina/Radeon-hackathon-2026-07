from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.rag.corpus import clean_legal_text, load_manifest, split_legal_text
from app.schemas.legal import LegalConclusion


def test_manifest_has_versioned_authoritative_documents_and_unique_chunks():
    documents, chunks = load_manifest("data/laws/source_manifest.json")
    assert len(documents) >= 10
    assert len(chunks) >= 40
    assert len({item.document_id for item in documents}) == len(documents)
    assert len({item.content_hash for item in chunks}) == len(chunks)
    assert all(str(item.source_url).startswith("https://") for item in documents)
    assert all(item.version and item.effective_date for item in chunks)
    assert all(item.page_or_location and item.text for item in chunks)


def test_clean_and_article_paragraph_item_split():
    text = "\ufeff第一条\u3000第一款内容。\r\n（二）第二项内容。\r\n第二条 第二条内容。"
    assert "\r" not in clean_legal_text(text)
    sections = split_legal_text(text, page_or_location="正文")
    assert [item["article_no"] for item in sections] == [
        "第一条",
        "第一条",
        "第二条",
    ]
    assert sections[1]["paragraph_no"] == "第2款"
    assert sections[1]["item_no"] == "第二项"


def test_deterministic_legal_conclusion_requires_citation():
    with pytest.raises(ValidationError, match="requires at least one citation"):
        LegalConclusion(statement="确定结论", certainty="deterministic")
