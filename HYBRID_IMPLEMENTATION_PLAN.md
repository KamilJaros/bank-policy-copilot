# 🚀 Hybrid Approach Implementation Plan

> **Superseded historical plan.** Its production-readiness claims, file
> references, proposed rules and EPIC 2 description are outdated or unverified.
> The user-defined EPIC 2 concerns lexical retrieval with citations.
> See [README](README.md) for the current state.

**Status**: Planning  
**Timeline**: 15-20 hours  
**Expected Outcome**: Production-grade system with ML extensibility

---

## 📋 Executive Summary

**What we have**:
- My approach: Generic, extensible, ML-ready router (50% test pass rate)
- Gemini's approach: Business-specific, production-ready logic (100% deterministic)

**What we'll build**:
- Hybrid system: Best of both worlds
- Phase 1 (This week): Add Gemini's business logic layer
- Phase 2 (EPIC 2): Full LLM integration with parameter extraction

---

## 🎯 Specific Improvements

### 1. Enhance Document Structure

**Current** (Mine):
```markdown
# KYC_Policy_v2.1.md
## 3.2.1 Identity Verification - Standard Process
Organizations must verify identity through government-issued ID...
```

**Target** (Hybrid):
```markdown
---
doc_id: POL-KYC-001
title: KYC Identity Verification and Data Update Procedure
version: "2.4"
effective_date: "2026-01-15"
owner: Compliance Department
---

# § 1. Scope and Frequency of KYC Reviews

1.1. The Bank conducts customer identity verification (KYC) upon establishment of a customer relationship...

1.2. In the event of identity document expiration in the records system, 
the customer's account receives `KYC_EXPIRED` status after 14 days...

# § 2. Exceptions in KYC Renewal Process

2.1. A customer temporarily residing outside the country may submit a declaration...

2.2. Reports concerning discrepancies between data in the identity document 
and the PESEL registry resulting from an incomplete form field...
```

**Action**: 
- [ ] Update all 4 policy documents with § markers
- [ ] Enhance metadata (owner, effective_date)
- [ ] Add status codes (e.g., `KYC_EXPIRED`, `PEP`)
- [ ] **Time**: ~4 hours

---

### 2. Extend Schema with Gemini's Fields

**Current** (Mine):
```python
class PolicyCopilotDecision(BaseModel):
    route: RoutePath
    answer: str
    citations: List[Citation]
    policy_gaps: List[PolicyGap]
    process_improvement: Optional[ProcessImprovement]
    confidence: float
    reasoning: str
    escalation_required: bool
```

**Target** (Hybrid):
```python
class PolicyCopilotDecision(BaseModel):
    route: RoutePath
    answer: str
    citations: List[Citation]
    policy_gaps: List[PolicyGap]
    process_improvement: Optional[ProcessImprovement]
    confidence: float
    
    # From my approach:
    reasoning: str
    escalation_required: bool
    
    # NEW - From Gemini's approach:
    matched_policy_hint: Optional[str] = None  # e.g., "POL-KYC-001 § 2.2"
    rationale_detailed: Optional[str] = None   # Business logic explanation
    business_params_applied: Optional[dict] = None  # e.g., {"amount_pln": 95}
    # Example:
    # {
    #   "amount_pln": 95.0,
    #   "prior_claims_180d": 0,
    #   "threshold_applied": 150.0,
    #   "decision_rule": "amount <= 150 AND prior_claims == 0 → DETERMINISTIC_RULE"
    # }
```

**Action**:
- [ ] Add 3 new fields to PolicyCopilotDecision
- [ ] Update Citation to include policy_hint
- [ ] Update examples in schema
- [ ] **Time**: ~2 hours

---

### 3. Add Business Context to Router

**Current** (Mine):
```python
class TriageRouter:
    def route(
        self,
        query: str,
        retrieved_snippets: Optional[List[str]] = None,
        context: Optional[str] = None
    ) -> Tuple[str, float, str]:
        # Only looks at query text and snippets
        # Returns: (route, confidence, reasoning)
```

**Target** (Hybrid):
```python
class TriageRouter:
    def route(
        self,
        query: str,
        retrieved_snippets: Optional[List[str]] = None,
        context: Optional[str] = None,
        # NEW - Gemini's business parameters:
        amount_pln: Optional[float] = None,
        kyc_status: Optional[str] = None,
        has_missing_form_field: bool = False,
        is_pep_or_fraud: bool = False,
        prior_claims_180d: int = 0,
    ) -> Tuple[str, float, str, dict]:
        # Now can make business-aware decisions
        # Returns: (route, confidence, reasoning, business_params)
        
        # First check business rules (Gemini's approach)
        if self._check_deterministic_business_rules(
            amount_pln, kyc_status, prior_claims_180d
        ):
            return "DETERMINISTIC_RULE", 1.0, reason, params
        
        # Then check patterns (my approach)
        if self._check_process_patterns(query):
            return "PROCESS_CHANGE", score, reason, params
        
        # Finally evaluate coverage (my approach)
        return "POLICY_GUIDANCE", score, reason, params
```

**Action**:
- [ ] Update router.route() signature
- [ ] Add business rule evaluation (from Gemini)
- [ ] Keep pattern matching (my approach)
- [ ] Return business_params in decision
- [ ] **Time**: ~6 hours

---

### 4. Business Rule Engine

**New File**: `src/triage/business_rules.py`

```python
"""
Business rule engine inspired by Gemini's approach.
Handles deterministic decisions based on business parameters.
"""

from dataclasses import dataclass

@dataclass
class BusinessRuleResult:
    matched: bool
    rule_name: str
    confidence: float
    rationale: str
    policy_hint: str


class BusinessRuleEngine:
    """
    Deterministic rules for banking domain.
    Based on Polish banking regulations and policy documents.
    """
    
    def evaluate_complaint_fast_track(
        self,
        amount_pln: float,
        prior_claims_180d: int
    ) -> BusinessRuleResult:
        """
        Fast-Track Rule: Automatic complaint approval for small amounts
        Source: POL-CMP-003 § 2.1
        """
        if amount_pln <= 150.0 and prior_claims_180d == 0:
            return BusinessRuleResult(
                matched=True,
                rule_name="COMPLAINT_FAST_TRACK",
                confidence=1.0,
                rationale=(
                    f"Card complaint for amount {amount_pln:.2f} PLN (≤ 150 PLN) "
                    f"without prior complaints within 180 days "
                    f"→ automatic conditional approval"
                ),
                policy_hint="POL-CMP-003 § 2.1"
            )
        return BusinessRuleResult(
            matched=False,
            rule_name="COMPLAINT_FAST_TRACK",
            confidence=0.0,
            rationale="",
            policy_hint=""
        )
    
    def evaluate_kyc_expired_block(
        self,
        kyc_status: str,
        amount_pln: float
    ) -> BusinessRuleResult:
        """
        KYC Expiry Rule: Block transactions above threshold
        Source: POL-KYC-001 § 3.1
        """
        if kyc_status == "KYC_EXPIRED" and amount_pln > 5000.0:
            return BusinessRuleResult(
                matched=True,
                rule_name="KYC_EXPIRED_BLOCK",
                confidence=1.0,
                rationale=(
                    f"KYC_EXPIRED status for a transaction of {amount_pln:.2f} PLN (> 5,000 PLN) "
                    f"→ automatic block until the document is renewed"
                ),
                policy_hint="POL-KYC-001 § 3.1"
            )
        return BusinessRuleResult(
            matched=False,
            rule_name="KYC_EXPIRED_BLOCK",
            confidence=0.0,
            rationale="",
            policy_hint=""
        )
    
    def evaluate_pep_escalation(
        self,
        is_pep_or_fraud: bool
    ) -> BusinessRuleResult:
        """
        PEP Rule: Escalate to senior analyst
        Source: POL-KYC-001 § 3.2
        """
        if is_pep_or_fraud:
            return BusinessRuleResult(
                matched=True,
                rule_name="PEP_ESCALATION",
                confidence=1.0,
                rationale=(
                    "Case involves elevated regulatory risk (PEP/phishing) "
                    "→ mandatory decision by authorized analyst required"
                ),
                policy_hint="POL-KYC-001 § 3.2"
            )
        return BusinessRuleResult(
            matched=False,
            rule_name="PEP_ESCALATION",
            confidence=0.0,
            rationale="",
            policy_hint=""
        )
    
    def evaluate_process_error(
        self,
        has_missing_form_field: bool
    ) -> BusinessRuleResult:
        """
        Process Error Rule: Flag for process improvement
        Source: POL-KYC-001 § 2.2, POL-LIM-002 § 3.1
        """
        if has_missing_form_field:
            return BusinessRuleResult(
                matched=True,
                rule_name="PROCESS_ERROR_DETECTED",
                confidence=1.0,
                rationale=(
                    "Issue stems from missing data validation in source system. "
                    "Applying LLM would mask defect instead of fixing it."
                ),
                policy_hint="POL-KYC-001 § 2.2 / POL-LIM-002 § 3.1"
            )
        return BusinessRuleResult(
            matched=False,
            rule_name="PROCESS_ERROR_DETECTED",
            confidence=0.0,
            rationale="",
            policy_hint=""
        )


# Singleton instance
rules_engine = BusinessRuleEngine()
```

**Action**:
- [ ] Create src/triage/business_rules.py
- [ ] Implement all Gemini's rules
- [ ] Add more Polish domain-specific rules
- [ ] Create tests for each rule
- [ ] **Time**: ~8 hours

---

### 5. Update Test Suite

**Current**: 20 generic test cases (50% pass)

**Target**: 
- Keep 20 existing tests
- Add 10 Gemini-style context-based tests
- Create business rule validation suite

**New Tests**:
```python
def test_complaint_fast_track():
    """Fast-track approval for small complaints"""
    route, conf, reason, params = router.route(
        query="Card transaction complaint for 95 PLN",
        amount_pln=95.0,
        prior_claims_180d=0
    )
    assert route == "DETERMINISTIC_RULE"
    assert conf == 1.0
    assert "POL-CMP-003" in reason

def test_kyc_expired_block():
    """Block transactions when KYC expired"""
    route, conf, reason, params = router.route(
        query="Transfer for 10,000 PLN",
        amount_pln=10000.0,
        kyc_status="KYC_EXPIRED"
    )
    assert route == "DETERMINISTIC_RULE"
    assert conf == 1.0

def test_pep_escalation():
    """Escalate PEP cases to analyst"""
    route, conf, reason, params = router.route(
        query="New customer - check for PEP status",
        is_pep_or_fraud=True
    )
    assert route == "HITL_ESCALATION"
    assert conf >= 0.95
```

**Action**:
- [ ] Add 10-15 context-based tests
- [ ] Keep existing pattern-based tests
- [ ] Run hybrid suite
- [ ] **Time**: ~3 hours

---

## 📅 Implementation Timeline

| Phase | Task | Hours | Timeline |
|-------|------|-------|----------|
| **1** | Update policy documents (§ markers) | 4 | Day 1-2 |
| **2** | Extend schema with new fields | 2 | Day 2 |
| **3** | Add business rules engine | 8 | Day 3-4 |
| **4** | Enhance router with context params | 6 | Day 5 |
| **5** | Add tests for hybrid approach | 3 | Day 5-6 |
| **6** | Documentation & examples | 2 | Day 6 |
| **TOTAL** | | **25 hours** | **1 week** |

---

## 🎯 Milestones

### ✅ Week 1: Hybrid Foundation Ready
- Policy documents updated with § structure
- Schema extended
- Business rules engine implemented
- Tests passing
- Ready for EPIC 2

### 📅 Week 2-3: EPIC 2 - LLM Integration
- Integrate Claude for borderline cases
- Build parameter extraction pipeline
- Semantic routing

### 📅 Week 4: Production Ready
- Full validation on 100+ test cases
- Performance optimization
- Deployment preparation

---

## 💡 Key Benefits

✅ **Immediate Production Use** - Gemini's business logic works NOW  
✅ **ML-Ready Foundation** - My architecture supports future enhancement  
✅ **100% Deterministic** - Business rules have 1.0 confidence  
✅ **Polish Domain Specific** - Handles local regulations  
✅ **Audit Trail** - Full visibility into every decision  
✅ **Extensible** - Easy to add new rules  

---

## 🚀 Next Steps

**Recommendation**: IMPLEMENT HYBRID APPROACH

1. ✅ Approve hybrid design (this document)
2. ⏳ Update policy documents (4 hours)
3. ⏳ Implement business rules engine (8 hours)
4. ⏳ Run test suite (3 hours)
5. ⏳ Update documentation (2 hours)

**Expected Result**: Production-grade system that's also LLM-extensible! 🎉

---

**Questions?** Compare against COMPARISON_GEMINI_VS_COPILOT.md for full analysis.
