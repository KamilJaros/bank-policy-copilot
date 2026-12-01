# EPIC 2: Contextual Policy Retrieval with Citations

**Scope:** US-2.1 (policy parsing and chunking) and US-2.2 (lexical retrieval)

**Snapshot date:** 2026-12-01

This report describes the retrieval epic provided by the project owner. It is
separate from the earlier hybrid-routing experiment documented in
[PHASE_2_COMPLETION_REPORT.md](PHASE_2_COMPLETION_REPORT.md).

## Deliverables

### US-2.1: Parse and Chunk Policy Documents

[The parser](src/ingestion/parser.py) reads YAML frontmatter and splits policy
documents at numbered `# §` headings. Each `PolicyChunk` retains the document
ID, title, version, effective date, owner, section title, and complete section
content. Paragraph conditions remain together within their section.

The loader ignores the directory README and reports invalid YAML, missing or
empty required metadata, duplicate document or section IDs, missing sections,
and unclosed Markdown code fences. The sample corpus contains three fictional English
documents and eight indexed sections:

| Document | Version | Sections | Subject |
| --- | --- | --- | --- |
| [POL-KYC-001](docs/policies/POL-KYC-001.md) | 2.4 | 3 | Identity verification and KYC |
| [POL-LIM-002](docs/policies/POL-LIM-002.md) | 1.9 | 3 | Transaction limits |
| [POL-CMP-003](docs/policies/POL-CMP-003.md) | 3.1 | 2 | Payment complaints |

### US-2.2: Search and Citation Metadata

[The retriever](src/ingestion/retriever.py) builds an in-memory BM25 index
over section text and metadata. It applies lightweight token normalization,
including simple Polish suffix handling, and boosts explicit document IDs and
paragraph references. Search results include a score, citation label, chunk
ID, document metadata, section, and complete content.

The current corpus and acceptance examples are in English, as agreed for this
project. The retriever does not translate between Polish and English.

## Verification

Run from the repository root after installing the minimal dependencies in
[README](README.md#setup-and-installation):

```bash
python -m pytest -q tests/test_ingestion.py
```

Result on 2026-12-01: **9 passed**, with four existing Pydantic deprecation
warnings. The regression tests check YAML parsing, complete sections and
conditions, citation metadata, explicit section references, invalid input,
fenced headings, and the following example searches:

| Query | Expected top result |
| --- | --- |
| KYC renewal extension for a customer abroad | `POL-KYC-001 § 2` |
| One-time limit increase to purchase real estate | `POL-LIM-002 § 2` |
| Chargeback complaint response deadline | `POL-CMP-003 § 1` |
| Cryptocurrency loans | No result for the tested wording |

These are focused regression cases, not a measured evaluation of overall
retrieval accuracy.

## Limitations and Follow-up

- An empty result indicates no lexical match above the score threshold; it
  does **not** prove a policy gap. A match also does not prove applicability.
- Search is lexical and in-memory; there are no embeddings, persistent index,
  translation, LLM-generated answers, or automatic policy-gap detection.
- The YAML parser runs in pure-Python mode and the BM25 implementation uses
  the standard library. Other project dependencies may include native code.
- The full dependency manifest currently fails to resolve
  `python-markdown==3.5.0`; use the minimal installation documented in
  [README](README.md#setup-and-installation).
- Retrieved results can be passed to the existing orchestrator, but their
  applicability and any final policy decision require appropriate human review.

The prototype uses fictional policies and is not production ready.
