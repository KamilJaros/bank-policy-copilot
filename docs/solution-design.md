# Solution Design: Bank Policy & Procedure Copilot + Process-vs-AI Triage

## 1. Executive Summary

**Bank Policy & Procedure Copilot + Process-vs-AI Triage** is an intelligent assistant that supports banking analysts, compliance teams, and process owners in working with unstructured documentation (regulations, operational procedures, KYC/AML policies, limit tables).

**Core Value Propositions:**
1. Retrieves relevant policy clauses with explicit source citations (document ID, version, section)
2. Explicitly distinguishes situations where an LLM adds genuine value from cases where a **process change**, **hard rule**, or **deterministic lookup** is more reliable and simpler
3. Flags policy gaps and ambiguous cases for explicit human review (HITL) rather than inventing unverified interpretations
4. Provides structured, validated output conforming to a Pydantic contract, enabling downstream audit and automation

---

## 2. Architecture and Data Flow

### High-Level Flow Diagram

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
            │  Streamlit│      │ Evaluation│  │ Logging /│
            │   Review UI      │  Suite   │  │  Audit   │
            └───────────┘      └──────────┘  └──────────┘
```

### Key Components

#### 1. **Ingestion & Retrieval** (`src/ingestion/`)
- **Document Corpus**: Banking procedures, regulations, KYC/AML policies, limit tables
- **Chunking**: Split documents into sections/paragraphs while preserving headers and metadata
- **Metadata**: Each chunk carries `doc_id`, `section`, `version`, `effective_date`
- **Search Index**: Hybrid keyword + vector embeddings for retrieval

**Responsibilities:**
- Load and parse policy documents
- Split into semantic units (sections, subsections, paragraphs)
- Build search indices for retrieval
- Return snippets with full source metadata

#### 2. **Triage Module** (`src/triage/`)
- **Route Classification**: Evaluates each query and selects the optimal path
- **Process-vs-AI Logic**: Identifies when issue stems from missing form field, inconsistent status, or fixed threshold
- **Context Analysis**: Examines query complexity, specificity, and coverage in knowledge base

**Routing Paths:**

| Route | Condition | Output |
|-------|-----------|--------|
| **DETERMINISTIC_RULE** | Query maps to a fixed rule, threshold, or lookup table | Rule definition + stakeholder recommendation |
| **PROCESS_CHANGE** | Issue stems from flawed process (manual re-keying, missing field) | Process improvement proposal + business rationale |
| **POLICY_GUIDANCE** | Answer found in documents with high confidence | Retrieved excerpts + citations + source metadata |
| **HITL_ESCALATION** | Ambiguous query, conflicting rules, or policy gaps | Flagged items + missing coverage + escalation notice |

**Implementation Pattern:**
```python
# Pseudocode
def triage(query: str, retrieval_results: List[Snippet]) -> Route:
    # 1. Check for deterministic patterns
    if matches_rule_pattern(query):
        return DETERMINISTIC_RULE
    
    # 2. Check for process-smell patterns
    if has_process_smell(query):
        return PROCESS_CHANGE
    
    # 3. Evaluate retrieval coverage
    if high_confidence_coverage(retrieval_results):
        return POLICY_GUIDANCE
    
    # 4. Default to escalation
    return HITL_ESCALATION
```

#### 3. **Copilot & Schema** (`src/copilot/`)
- **Pydantic Contract**: `PolicyCopilotDecision` enforces consistent output structure
- **Citation-Grounded Generation**: LLM-generated answers must cite retrieved snippets
- **Gap Flagging**: Explicitly tracks missing policy coverage
- **Safe Fallback**: Handles validation failures gracefully

**PolicyCopilotDecision Schema:**
```python
class Citation(BaseModel):
    doc_id: str                  # e.g., "KYC_POLICY_v2.1"
    section: str                 # e.g., "3.2 Identity Verification"
    version: str                 # e.g., "2.1"
    effective_date: str          # e.g., "2024-01-15"
    text: str                    # Retrieved snippet text

class PolicyCopilotDecision(BaseModel):
    route: Literal[
        "DETERMINISTIC_RULE",
        "PROCESS_CHANGE",
        "POLICY_GUIDANCE",
        "HITL_ESCALATION"
    ]
    answer: str                  # Main response text
    citations: List[Citation]    # Source references
    missing_policy_coverage: List[str]  # Explicit gaps
    process_improvement_note: Optional[str]  # For PROCESS_CHANGE route
```

#### 4. **Review UI** (`src/ui/`)
- **Lightweight Interface**: Streamlit-based reviewer dashboard
- **Decision Transparency**: Displays query, route, answer, citations, process notes
- **Approval Workflow**: Allow analysts to approve, comment, or escalate
- **Audit Trail**: Log all decisions for compliance review

#### 5. **LLMOps & Evaluation** (`evals/`)
- **Test Suite**: Scenarios covering all four routes + edge cases
- **Metrics**:
  - Routing accuracy (does it select the right path?)
  - Citation precision (are citations accurate and relevant?)
  - Hallucination detection (does the model invent facts?)
  - Policy gap flagging (are uncovered areas correctly identified?)
  - Latency and token cost per model

- **Model Comparison**: Primary model (e.g., GPT-4o) vs. lightweight model (e.g., GPT-4o-mini) on routing/classification tasks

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
Query: "What fields are required when onboarding a customer?"
Analysis: Issue is likely missing form field in the system
Route: PROCESS_CHANGE
Recommendation: "Add 'Email' field to onboarding form; update validation rules"
```

### ADR-02: Source Citations and Explicit Policy Gap Flagging

**Context:**  
In banking and compliance, an unverified interpretation of a rule can lead to operational error or regulatory non-compliance. Policy analysts need to trust that claims come from actual policy documents, not model hallucinations.

**Decision:**  
Every procedure-backed claim must link to specific document excerpts with full metadata (`doc_id`, `version`, `effective_date`, `section`). Missing coverage is explicitly flagged in `missing_policy_coverage` and may trigger `HITL_ESCALATION`.

**Consequences:**
- ✅ Improves transparency and auditability
- ✅ Reduces hallucination risk and regulatory exposure
- ✅ Enables policy version tracking and compliance validation
- ⚠️ Requires well-structured document corpus with clear sections/metadata
- ⚠️ May result in "escalation" for edge cases rather than definitive answers

**Example:**
```
Query: "What is the maximum delay for responding to a data subject access request?"
Retrieved Citation:
  - Doc: "Data_Protection_Policy_v3.0"
  - Section: "5.3 DSAR Response Timelines"
  - Text: "Organizations must respond within 30 calendar days..."

Output Route: POLICY_GUIDANCE
Citations: [Citation(...)]
Missing Coverage: [] (empty—policy clearly addresses this)
```

### ADR-03: Pydantic Contract and Task-Aligned Model Selection

**Context:**  
Different tasks have different latency, cost, and precision requirements. A routing/classification task might be handled well by a lightweight model (GPT-4o-mini, Claude-Haiku), while complex multi-section synthesis may require a larger model (GPT-4o, Claude-Opus).

**Decision:**  
1. All assistant outputs pass through Pydantic schema validation
2. The evaluation layer compares different model configurations on a shared test suite
3. Models are selected per-task based on cost/quality tradeoffs

**Consequences:**
- ✅ Consistent output structure regardless of underlying model
- ✅ Measurable basis for cost optimization
- ✅ Easy to swap models or run A/B tests
- ⚠️ Requires evaluation infrastructure and test coverage
- ⚠️ Model selection decisions must be documented and regularly reviewed

**Example:**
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

### Document & Chunk Structure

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

### Triage Request & Response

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

### Phase 1: Foundation (Weeks 1-2)
- [ ] Set up document corpus with metadata (`docs/policies/`)
- [ ] Implement chunking and indexing (`src/ingestion/chunker.py`)
- [ ] Define Pydantic schema (`src/copilot/schema.py`)
- [ ] Create basic retrieval pipeline

### Phase 2: Triage & Routing (Weeks 2-3)
- [ ] Implement triage heuristics (`src/triage/router.py`)
- [ ] Integrate LLM for complex routing decisions
- [ ] Add validation and fallback handling

### Phase 3: LLM Integration & Output (Weeks 3-4)
- [ ] Citation-grounded answer generation
- [ ] Gap flagging logic
- [ ] Pydantic validation with safe fallback

### Phase 4: Evaluation & Optimization (Weeks 4-5)
- [ ] Build evaluation test suite (`evals/test_cases.json`)
- [ ] Implement model comparison framework (`evals/run_evals.py`)
- [ ] Optimize prompt engineering and model selection

### Phase 5: UI & Deployment (Weeks 5-6)
- [ ] Develop Streamlit review interface (`src/ui/app.py`)
- [ ] Add logging and audit trails
- [ ] Deploy and validate with stakeholders

---

## 6. Risk, Limitation, and Control Matrix

| Risk / Limitation | Impact | Likelihood | Control in Solution |
|---|---|---|---|
| **Hallucinated policy clause or outdated version** | High | Medium | ✅ Cite specific excerpts with doc_id, section, version. Explicitly flag gaps in `missing_policy_coverage`. Never present unverified facts as certain. |
| **Applying LLM where hard rule or process fix suffices** | Medium | Medium | ✅ `DETERMINISTIC_RULE` and `PROCESS_CHANGE` paths in triage. Process change recommendations for stakeholders. Regular evaluation of routing decisions. |
| **Inconsistent model output format** | Medium | Low | ✅ Pydantic schema validation on all outputs. Safe fallback handling for validation errors. |
| **PII exposure or ambiguous decision in high-risk cases** | High | Low | ✅ Restrict inputs to anonymized queries and de-identified policy documents. Enforce `HITL_ESCALATION` on ambiguity or high-risk scenarios. Manual review gate for sensitive operations. |
| **Model drift or degradation over time** | Medium | Low | ✅ Continuous evaluation on shared test suite. Alert on metric degradation. Regular model updates and retraining. |
| **Insufficient policy coverage or outdated documents** | High | Medium | ✅ Explicit policy gap flagging. Document version tracking. Regular policy review and update cycles. |
| **Policy interpretation conflicts (e.g., different procedures suggest different rules)** | Medium | Medium | ✅ Flag conflicts explicitly. Route to `HITL_ESCALATION` when conflict detected. Escalation metadata includes conflicting excerpts. |

---

## 7. Success Criteria and Metrics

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
# Install dependencies
pip install -r requirements.txt

# Run ingestion and indexing
python src/ingestion/build_index.py

# Run evaluation on test suite
python evals/run_evals.py

# Start UI
streamlit run src/ui/app.py
```

### Production Deployment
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
- **Streamlit**: Rapid UI development for ML workflows (https://streamlit.io/)
- **LLMOps**: Evaluation and monitoring frameworks (Chip Huyen's LLMOps course)

---

**Document Version**: 1.0  
**Last Updated**: 2026-11-30  
**Author**: AI Solution Design Team
