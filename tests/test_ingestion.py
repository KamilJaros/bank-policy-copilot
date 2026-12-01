from pathlib import Path

import pytest

from src.ingestion import PolicyRetriever, chunk_policy_document, load_policy_corpus
from src.ingestion.retriever import tokenize


POLICIES = Path(__file__).resolve().parents[1] / "docs" / "policies"


@pytest.mark.parametrize(
    ("query", "expected_id"),
    [
        ("A customer abroad requests an extension for KYC document renewal", "POL-KYC-001::§2"),
        ("One-time limit increase to purchase real estate", "POL-LIM-002::§2"),
        ("How many days does a chargeback complaint with a card scheme take?", "POL-CMP-003::§1"),
    ],
)
def test_retrieval_returns_expected_section_with_metadata(query, expected_id):
    results = PolicyRetriever.from_directory(POLICIES).search(query, top_k=2)
    assert results[0]["chunk_id"] == expected_id
    assert set(results[0]) == {
        "score", "citation", "chunk_id", "doc_id", "title", "version",
        "effective_date", "owner", "section", "content",
    }
    assert results[0]["version"] and results[0]["effective_date"]
    assert results[0]["doc_id"] in results[0]["citation"]


def test_retrieval_preserves_full_section_and_boundary_conditions():
    retriever = PolicyRetriever.from_directory(POLICIES)
    assert len(retriever.chunks) == 8
    result = retriever.search("POL-KYC-001 § 2", top_k=1)[0]
    assert result["chunk_id"] == "POL-KYC-001::§2"
    assert "up to 30 days" in result["content"]
    assert "no AML alerts in the past 12 months" in result["content"]
    assert "2.2." in result["content"]
    assert result["version"] == "2.4"
    assert result["effective_date"] == "2026-01-15"


def test_no_match_and_explicit_section_matching():
    retriever = PolicyRetriever.from_directory(POLICIES)
    assert retriever.search("Does the bank grant cryptocurrency loans?") == []
    assert retriever.search("§ 20") == []
    assert retriever.search("POL-KYC-001 §2.1", top_k=1)[0]["chunk_id"] == "POL-KYC-001::§2"
    assert retriever.search("") == []


def test_yaml_frontmatter_and_whole_sections(tmp_path):
    path = tmp_path / "policy.md"
    path.write_text(
        '---\ndoc_id: TEST-001\ntitle: "Title: with colon"\nversion: "1.0"\n'
        'effective_date: 2026-01-15\nowner: "Owner #1"\n---\n'
        '# § 1. First\n1.1. Full condition.\n\n1.2. Exception.\n\n'
        '# § 2. Second\n2.1. Another condition.\n',
        encoding="utf-8",
    )
    chunks = chunk_policy_document(path)
    assert len(chunks) == 2
    assert chunks[0].title == "Title: with colon"
    assert chunks[0].owner == "Owner #1"
    assert chunks[0].effective_date == "2026-01-15"
    assert chunks[0].content == "1.1. Full condition.\n\n1.2. Exception."
    assert chunks[1].chunk_id == "TEST-001::§2"


def test_reject_invalid_documents_and_missing_corpus(tmp_path):
    path = tmp_path / "policy.md"
    path.write_text("---\ndoc_id: TEST\n---\n# § 1. Test\nText", encoding="utf-8")
    with pytest.raises(ValueError, match="title"):
        chunk_policy_document(path)
    path.write_text("No frontmatter", encoding="utf-8")
    with pytest.raises(ValueError, match="frontmatter"):
        chunk_policy_document(path)
    with pytest.raises(FileNotFoundError):
        load_policy_corpus(tmp_path / "missing")
    path.unlink()
    (tmp_path / "README.md").write_text("# Not a policy", encoding="utf-8")
    with pytest.raises(ValueError, match="No policy documents"):
        load_policy_corpus(tmp_path)


def test_fenced_heading_is_part_of_section(tmp_path):
    path = tmp_path / "policy.md"
    path.write_text(
        '---\ndoc_id: TEST\ntitle: Test\nversion: "1"\n'
        'effective_date: "2026-01-15"\nowner: Test\n---\n'
        '# § 1. First\n```\n# § 2. Not a real heading\n```\n'
        '# § 2. Second\nText\n',
        encoding="utf-8",
    )
    chunks = chunk_policy_document(path)
    assert len(chunks) == 2
    assert "# § 2. Not a real heading" in chunks[0].content


def test_polish_inflection_and_score_validation():
    assert tokenize("reklamacja reklamacji") == ["reklamacj", "reklamacj"]
    retriever = PolicyRetriever([])
    assert retriever.search("missing") == []
    with pytest.raises(ValueError, match="top_k"):
        retriever.search("query", top_k=0)
