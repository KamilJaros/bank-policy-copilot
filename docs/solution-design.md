# Solution Design: Bank Policy & Procedure Copilot + Process-vs-AI Triage

## 1. Executive Summary

**Bank Policy & Procedure Copilot + Process-vs-AI Triage** is an intelligent assistant that supports banking analysts, compliance teams, and process owners in working with unstructured documentation (regulations, operational procedures, KYC/AML policies, limit tables).

**Status:** This document describes the intended design as well as the current
prototype. Only YAML parsing, full-section lexical retrieval, basic triage,
selected sample-corpus rules, the Pydantic decision contract, offline extractive
guidance, opt-in Gemini synthesis, a small evaluation runner, and a local
browser review prototype are implemented. Definitive policy-gap detection and
production audit controls are not implemented; no live model evaluation has
been verified. The sample policies are fictional; the prototype is not
production ready.

**Target Value Propositions:**
1. Retrieves relevant policy clauses with explicit source citations (document ID, version, section)
2. Explicitly distinguishes situations where an LLM adds genuine value from cases where a **process change**, **hard rule**, or **deterministic lookup** is more reliable and simpler
3. Flags policy gaps and ambiguous cases for explicit human review (HITL) rather than inventing unverified interpretations
4. Provides structured, validated output conforming to a Pydantic contract, enabling downstream audit and automation

---

## 2. Architecture and Data Flow

### Target High-Level Flow Diagram

The diagram includes planned vector search and production audit components.
The implemented local UI and plaintext review log are prototypes, not a
production deployment. This is not a diagram of a fully implemented pipeline.

```
┌─────────────────────────────────────────────────────────────┐
│                   KNOWLEDGE & REQUEST SOURCES                │
│  ┌────────────────────┐         ┌──────────────────────────┐ │
│  │  Banking Documents │         │  Query / Request         │ │
│  │  (policies, procs, │         │  (analyst, compliance,   │ │
│  │   regulations)     │         │   operations)            │ │
│  └────────────────────┘         └──────────────────────────┘ │
└──────────────┬────────────────────────────────────┬──────────┘
               │                                    │
               ▼                                    ▼
        ┌──────────────┐                   ┌──────────────┐
        │   Chunking   │                   │    Triage    │
        │   + Metadata │                   │   Module     │
        └──────┬───────┘                   └──────┬───────┘
               │                                  │
               ▼                                  │
        ┌──────────────┐                         │
        │ Search Index │                         │
        │  (keyword +  │                         │
        │   vector)    │                         │
        └──────┬───────┘                         │
               │                                 │
               └────────────────┬────────────────┘
                                ▼
                   ┌────────────────────────┐
                   │   Routing Decision     │
                   │ PROCESS_CHANGE /       │
                   │ DETERMINISTIC_RULE /   │
                   │ POLICY_GUIDANCE /      │
                   │ HITL_ESCALATION        │
                   └────────┬───────────────┘
                            │
                ┌───────────┼───────────┬──────────────┐
                ▼           ▼           ▼              ▼
        ┌────────────┐ ┌──────────┐ ┌───────────┐ ┌──────────┐
        │  Snippet   │ │   Rule   │ │ Procedure │ │  HITL    │
        │ Retrieval  │ │  Gen     │ │ Synthesis │ │ Escalation│
        │ with       │ │  with    │ │ with      │ │ with     │
        │ Citations  │ │ Stakholder│ │ Citations │ │ Gaps     │
        └─────┬──────┘ └────┬─────┘ └─────┬─────┘ └────┬─────┘
              │             │             │             │
              └─────────────┼─────────────┼─────────────┘
                            ▼
                ┌──────────────────────────┐
                │   Pydantic Validation    │
                │   PolicyCopilotDecision  │
                │  ✓ route                 │
                │  ✓ answer                │
                │  ✓ citations             │
                │  ✓ missing_policy_coverage
                │  ✓ process_improvement_note
                └──────────┬───────────────┘
                           │
                ┌──────────┴──────────┬────────────┐
                ▼                     ▼            ▼
            ┌───────────┐      ┌──────────┐  ┌──────────┐
            │ Local     │      │ Evaluation│  │ Logging /│
            │ Review UI │      │  Suite   │  │  Audit   │
            └───────────┘      └──────────┘  └──────────┘
```

### Key Components

#### 1. **Ingestion & Retrieval** (`src/ingestion/`)
- **Document Corpus**: Three fictional KYC, transaction-limit, and complaint procedures
- **Chunking**: Split documents into sections/paragraphs while preserving headers and metadata
- **Metadata**: Each chunk carries `doc_id`, `section`, `version`, `effective_date`
- **Search Index**: In-memory BM25 lexical retrieval is implemented; vector retrieval is planned.

**Responsibilities:**
- Load and parse policy documents
- Split into complete numbered sections, preserving their paragraphs
- Build search indices for retrieval
- Return snippets with full source metadata

The current implementation indexes complete `# §` sections from YAML-frontmatter
policy files. Searches return ranked sections and citation metadata, not
generated answers. A score threshold is only a lexical heuristic: neither a
match nor an empty result establishes policy coverage. The sample corpus and
queries are English; retrieval does not translate between languages.

#### 2. **Triage Module** (`src/triage/`)
- **Route Classification**: Uses explicit structured facts, limited text signals, and human-review fallback
- **Process-vs-AI Logic**: Identifies selected sample-corpus process issues and deterministic rules
- **Context Analysis**: Lexical overlap is only a heuristic, not verified policy coverage

**Routing Paths:**

| Route | Condition | Output |
|-------|-----------|--------|
| **DETERMINISTIC_RULE** | Query maps to a fixed rule, threshold, or lookup table | Rule definition + stakeholder recommendation |
| **PROCESS_CHANGE** | Issue stems from flawed process (manual re-keying, missing field) | Process improvement proposal + business rationale |
| **POLICY_GUIDANCE** | Candidate retrieved sections match an informational query | Candidate excerpts + citations for human verification |
| **HITL_ESCALATION** | Risk signal, incomplete case facts, or insufficient evidence | Reason for review |

**Implementation Pattern:**
```python
# Simplified description, not executable code
def triage(query, business_parameters, retrieval_results):
    if has_risk_signal(query) or has_structured_risk(business_parameters):
        return HITL_ESCALATION  # preserve any applicable suspension instruction
    if requires_outgoing_transaction_suspension(business_parameters):
        return DETERMINISTIC_RULE
    if has_documented_process_issue(business_parameters, query):
        return PROCESS_CHANGE
    if matches_complete_documented_rule(business_parameters):
        return DETERMINISTIC_RULE
    if is_informational_query(query) and candidate_sections_match(retrieval_results):
        return POLICY_GUIDANCE  # applicability still needs verification
    return HITL_ESCALATION
```

#### 3. **Copilot & Schema** (`src/copilot/`)
- **Pydantic Contract**: `PolicyCopilotDecision` enforces consistent output structure
- **Orchestration**: Applies sample-corpus rules and retrieves structured sections.
- **Synthesis**: Extractive offline guidance or Gemini after an explicit `mode="llm"` request.
- **Gap Flagging**: Records uncertainty for human review, not proof of missing coverage.
- **Validation**: Checks the output contract and verifies generated citations against retrieved text; Gemini failures escalate.

The Gemini request sends the query and retrieved excerpts to an external
provider. Only use authorized, non-sensitive data. Exact citations do not prove
the model's answer is supported or that the retrieved material covers the query;
human verification is essential.

**PolicyCopilotDecision Schema:**
```python
class PolicyCitation(BaseModel):
    doc_id: str
    version: str
    section: str
    quote: str

class PolicyCopilotDecision(BaseModel):
    route: Literal[
        "DETERMINISTIC_RULE",
        "PROCESS_CHANGE",
        "POLICY_GUIDANCE",
        "HITL_ESCALATION"
    ]
    answer: str                  # Main response text
    citations: list[PolicyCitation]
    missing_policy_coverage: str | None
    process_improvement_note: str | None
    requires_hitl: bool
    model_used: str
```

#### 4. **Review UI** (`src/ui/`) — Local prototype
- **Interface**: Python standard-library HTTP server bound to `127.0.0.1`;
  the minimal runtime does not require Streamlit or pandas.
- **Decision Transparency**: Displays the case, route, answer, citations and
  process notes; presets come from the fictional evaluation cases.
- **Review Workflow**: A reviewer can approve, comment, escalate, or flag a
  process ticket for the last evaluated case. Gemini requires explicit consent.
- **Local Log**: Optional review records are plaintext JSONL, not an
  authenticated or tamper-resistant compliance audit. Reviewer IDs are
  self-declared. Use fictional, non-sensitive data only.

#### 5. **LLMOps & Evaluation** (`evals/`)
- A small English golden set covers all routes, selected citations, required
  and forbidden answer terms, and uncertainty flags.
- The runner reports per-case checks, routing accuracy, end-to-end latency,
  request counts, and heuristic cost estimates. Its character-based cost model
  uses illustrative, unverified rates; it is not actual token usage or billing.
- The offline baseline is the default. Explicit model comparison sends eligible
  queries and excerpts to Gemini; no live comparison has been verified.
- The checks do not establish citation relevance, semantic grounding, the
  absence of hallucinations, or definitive policy coverage.

---

## 3. Architectural Decision Records (ADRs)

### ADR-01: Explicit "Process Change / Rule Instead of AI" Path

**Context:**  
In banking operations, many requests stem from missing form fields, inconsistent status values, or fixed thresholds. Using an LLM for these cases masks an underlying process defect rather than fixing it.

**Decision:**  
Introduce explicit `PROCESS_CHANGE` and `DETERMINISTIC_RULE` classifications in the triage module. These paths include a business-friendly recommendation for process owners or architects.

**Consequences:**
- ✅ Supports informed architectural and process improvement advisory
- ✅ Limits LLM usage to scenarios where it adds genuine value (interpretive/complex cases)
- ✅ Improves operational efficiency by addressing root causes
- ⚠️ Requires domain expertise to identify process patterns (implemented via triage rules/heuristics)

**Example:**
```
Query: "A limit application was rejected due to a missing authorization phone number"
Analysis: The authorization channel needs to be updated
Route: PROCESS_CHANGE
Recommendation: Update the customer's authorization channel
```

### ADR-02: Source Citations and Explicit Policy Gap Flagging

**Context:**  
In banking and compliance, an unverified interpretation of a rule can lead to operational error or regulatory non-compliance. Policy analysts need to trust that claims come from actual policy documents, not model hallucinations.

**Decision:**  
The target design links procedure-backed claims to document excerpts and flags
uncertainty for human review. The current contract records `doc_id`, `version`,
`section`, and a verbatim quote; the retriever additionally provides
`effective_date`. Rule references without retrieved sources are labeled in the
answer. Neither lexical retrieval nor citation matching proves coverage.

**Consequences:**
- ✅ Improves transparency and auditability
- ✅ Reduces hallucination risk and regulatory exposure
- ✅ Enables policy version tracking and compliance validation
- ⚠️ Requires well-structured document corpus with clear sections/metadata
- ⚠️ May result in "escalation" for edge cases rather than definitive answers

**Illustrative future example (not a document in the current corpus):**
```
Query: "What is the maximum delay for responding to a data subject access request?"
Retrieved Citation:
  - Doc: "Data_Protection_Policy_v3.0"
  - Section: "5.3 DSAR Response Timelines"
  - Text: "Organizations must respond within 30 calendar days..."

Output Route: POLICY_GUIDANCE
Citations: [PolicyCitation(...)]
Missing Coverage: None (subject to human verification)
```

### ADR-03: Pydantic Contract and Task-Aligned Model Selection

**Context:**  
Different tasks have different latency, cost, and precision requirements. A routing/classification task might be handled well by a lightweight model (GPT-4o-mini, Claude-Haiku), while complex multi-section synthesis may require a larger model (GPT-4o, Claude-Opus).

**Decision:**  
1. Orchestrator decisions pass through Pydantic schema validation
2. The evaluation runner can compare configured models on a shared small test set
3. Future model selection should consider per-task cost/quality tradeoffs

**Consequences:**
- ✅ Consistent output structure regardless of underlying model
- ✅ Measurable basis for cost optimization
- ✅ Easy to swap models or run A/B tests
- ⚠️ Requires evaluation infrastructure and test coverage
- ⚠️ Model selection decisions must be documented and regularly reviewed

**Illustrative future example (cost and latency are not measured):**
```
Task: Routing a query to one of four paths
Model: GPT-4o-mini (fast, cheap)
Cost: ~$0.001 per request
Latency: ~200ms

Task: Synthesizing a complex procedure answer across 3+ sections
Model: GPT-4o (larger, more capable)
Cost: ~$0.01 per request
Latency: ~1500ms
```

---

## 4. Data Models

### Target Document & Chunk Structure

The following is conceptual. The implemented `PolicyChunk` is a dataclass with
`chunk_id`, `doc_id`, `title`, `version`, `effective_date`, `owner`, `section`,
and `content`; it has no embeddings.

```python
class PolicyDocument(BaseModel):
    doc_id: str                  # Unique identifier (e.g., "KYC_POLICY_v2.1")
    title: str                   # e.g., "Know Your Customer Policy"
    version: str                 # e.g., "2.1"
    effective_date: str          # e.g., "2024-01-15"
    sections: List[DocumentSection]

class DocumentSection(BaseModel):
    section_id: str              # e.g., "3.2"
    title: str                   # e.g., "Identity Verification"
    content: str                 # Raw section text
    subsections: List[DocumentSection]  # Nested structure

class Chunk(BaseModel):
    chunk_id: str                # e.g., "KYC_v2.1_3.2.1"
    doc_id: str
    section: str                 # e.g., "3.2.1"
    section_title: str
    text: str                    # Chunk content
    version: str
    effective_date: str
    embeddings: Optional[List[float]]  # For vector search
```

### Target Triage Request & Response

These are conceptual models, not the current orchestrator interface. See the
[README](../README.md#routing-a-case) for a runnable example.

```python
class TriageRequest(BaseModel):
    query: str
    context: Optional[str]  # Optional user context
    retrieval_results: List[Chunk]  # Pre-retrieved snippets

class TriageResponse(BaseModel):
    route: Route
    confidence: float  # 0.0 to 1.0
    reasoning: str    # Explanation of routing decision
```

---

## 5. Implementation Guidance

The phases below are an illustrative roadmap, not a definition of the user's
epics or a delivery schedule.

### Phase 1: Foundation
- [x] Set up fictional policy documents with metadata (`docs/policies/`)
- [x] Implement section chunking and in-memory BM25 retrieval (`src/ingestion/`)
- [x] Define Pydantic schema (`src/copilot/schema.py`)

### Phase 2: Triage & Routing
- [x] Implement initial triage and selected sample-corpus rules
- [ ] Integrate LLM for complex routing decisions
- [x] Add validation and explicit human-review fallback for Gemini errors

### Phase 3: LLM Integration & Output (Weeks 3-4)
- [x] Offline extraction and opt-in Gemini with citation verification
- [x] Flag uncertain coverage for human review (not definitive gap detection)
- [x] Pydantic validation with human-review fallback

### Phase 4: Evaluation & Optimization (Weeks 4-5)
- [x] Build an initial evaluation test suite (`evals/test_cases.json`)
- [x] Implement an opt-in model comparison runner (`evals/run_evals.py`)
- [ ] Run and validate a live model comparison with appropriate safeguards
- [ ] Optimize prompt engineering and model selection

### Phase 5: UI & Deployment (Weeks 5-6)
- [x] Develop a local browser review prototype (`src/ui/app.py`)
- [x] Add optional plaintext local review logging
- [ ] Implement authenticated, tamper-resistant production audit trails
- [ ] Deploy and validate with stakeholders

---

## 6. Risk, Limitation, and Control Matrix

| Risk / Limitation | Impact | Likelihood | Control in Solution |
|---|---|---|---|
| **Hallucinated policy clause or outdated version** | High | Medium | Target: cite source excerpts and flag gaps. Current policy hints require verification; automatic gap detection is not implemented. |
| **Applying LLM where hard rule or process fix suffices** | Medium | Medium | Selected `DETERMINISTIC_RULE` and `PROCESS_CHANGE` paths are implemented. Broader evaluation is planned. |
| **Inconsistent model output format** | Medium | Low | Orchestrator output uses Pydantic validation; automatic validation-error recovery is not implemented. |
| **PII exposure or ambiguous decision in high-risk cases** | High | Low | Use anonymized input. The limited risk heuristics are not a privacy or compliance control. |
| **Model drift or degradation over time** | Medium | Low | Target: continuous evaluation and alerts; no model evaluation service is implemented. |
| **Insufficient policy coverage or outdated documents** | High | Medium | Target: gap detection and policy reviews. Human review remains necessary. |
| **Policy interpretation conflicts** | Medium | Medium | Target: identify and escalate conflicts. Automatic conflict escalation is not integrated into the orchestrator. |

---

## 7. Success Criteria and Metrics

The following are proposed targets, not measured current results.

### Functional Success
- [ ] All routing paths working end-to-end (PROCESS_CHANGE, DETERMINISTIC_RULE, POLICY_GUIDANCE, HITL_ESCALATION)
- [ ] 100% of policy-guided answers have citations with metadata
- [ ] Zero hallucinated policy references in production output
- [ ] Policy gaps explicitly flagged and routed for review

### Quality Metrics
- **Routing Accuracy**: >90% of test queries routed to correct path
- **Citation Precision**: >95% of citations match retrieved content
- **Hallucination Rate**: <1% of outputs contain invented facts
- **Gap Detection**: >95% of policy gaps correctly identified and flagged

### Operational Metrics
- **Latency**: <2s for routing, <5s for full answer (at 95th percentile)
- **Cost per Query**: <$0.02 for routing-only, <$0.05 for full answer
- **Uptime**: >99.5% availability in production

### User Satisfaction
- **Analyst NPS**: >7/10 on interface and answer quality
- **Process Owner Satisfaction**: Clear, actionable recommendations on process changes
- **Compliance Team Approval**: <5% of escalations require additional review (smooth HITL workflow)

---

## 8. Deployment Considerations

### Local Development
```bash
# See README for minimal installation instructions
python -c "from src.ingestion import PolicyRetriever; print(PolicyRetriever.from_directory().search('KYC renewal abroad'))"
python -m pytest -q
```

### Production Deployment (Planned)
- **API Layer**: REST or GraphQL endpoint wrapping the copilot
- **Logging & Monitoring**: Track routing decisions, latency, model cost, hallucination detection
- **Document Updates**: Version control for policy documents; rebuild index on updates
- **Model Management**: Store model configs; enable easy A/B testing
- **Audit Trail**: Log all queries, decisions, and human review actions

---

## 9. Future Enhancements

1. **Feedback Loop**: Track analyst feedback on routing decisions; fine-tune heuristics over time
2. **Policy Synthesis**: Auto-generate policy documents or compliance reports from Q&A interactions
3. **Multi-Language Support**: Extend to non-English banking regulations
4. **Federated Learning**: Train triage models on anonymized banking workflows across institutions
5. **Real-Time Policy Updates**: Automatically flag when policies change and re-evaluate previous decisions

---

## 10. References and Related Work

- **RAG Systems**: Retrieval-Augmented Generation for grounded answers (Lewis et al., 2020)
- **Pydantic**: Data validation using Python type hints (https://docs.pydantic.dev/)
- **LLMOps**: Evaluation and monitoring frameworks (Chip Huyen's LLMOps course)

---

**Document Version**: 1.0  
**Last Updated**: 2026-12-01
**Author**: AI Solution Design Team
