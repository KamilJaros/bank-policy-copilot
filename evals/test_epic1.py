"""
Test scenarios for EPIC 1 - Banking Knowledge Corpus & Process-vs-AI Assessment

Tests the triage router and policy guidance system with real banking scenarios.
Covers all 4 routing paths:
- DETERMINISTIC_RULE: Fixed thresholds and rules
- PROCESS_CHANGE: Process defects and missing form fields
- POLICY_GUIDANCE: Document-grounded answers with citations
- HITL_ESCALATION: Ambiguous or policy gaps requiring escalation
"""

from src.copilot.schema import (
    PolicyCopilotDecision,
    Citation,
    PolicyGap,
    ProcessImprovement,
)
from src.triage.router import TriageRouter


# ============================================================================
# DETERMINISTIC_RULE Test Cases
# ============================================================================

DETERMINISTIC_RULE_TESTS = [
    {
        "id": "DR-001",
        "query": "What is the maximum response time for a complaint?",
        "snippets": [
            "All complaints must receive a substantive response within 30 calendar days of receipt"
        ],
        "expected_route": "DETERMINISTIC_RULE",
        "expected_answer": "30 calendar days",
        "policy_ref": "COMPLAINT_HANDLING_v3.0",
        "section": "3.1",
    },
    {
        "id": "DR-002",
        "query": "What is the SAR filing deadline?",
        "snippets": [
            "A SAR must be filed within 30 calendar days of detection"
        ],
        "expected_route": "DETERMINISTIC_RULE",
        "expected_answer": "30 calendar days",
        "policy_ref": "AML_PROCEDURES_v1.3",
        "section": "4.1",
    },
    {
        "id": "DR-003",
        "query": "What is the structuring alert threshold in dollars?",
        "snippets": [
            "Deposits totaling $10,000 or more in a 24-hour period trigger structuring alert"
        ],
        "expected_route": "DETERMINISTIC_RULE",
        "expected_answer": "$10,000 in 24 hours",
        "policy_ref": "AML_PROCEDURES_v1.3",
        "section": "2.2",
    },
    {
        "id": "DR-004",
        "query": "What credit limit can someone with a 750+ credit score get automatically?",
        "snippets": [
            "Credit Score 750+ (Excellent): Minimum Limit $5,000, Maximum Limit $50,000, Approval Authority Automated"
        ],
        "expected_route": "DETERMINISTIC_RULE",
        "expected_answer": "$5,000 to $50,000 automatically",
        "policy_ref": "CREDIT_LIMITS_v1.5",
        "section": "2.1.1",
    },
    {
        "id": "DR-005",
        "query": "What is the CTR filing threshold?",
        "snippets": [
            "CTRs must be filed for cash transactions of exactly $10,000 or more in a single transaction"
        ],
        "expected_route": "DETERMINISTIC_RULE",
        "expected_answer": "$10,000 or more",
        "policy_ref": "AML_PROCEDURES_v1.3",
        "section": "5.1",
    },
]


# ============================================================================
# PROCESS_CHANGE Test Cases
# ============================================================================

PROCESS_CHANGE_TESTS = [
    {
        "id": "PC-001",
        "query": "How should we handle customers requesting to add their email address if the form doesn't have an email field?",
        "expected_route": "PROCESS_CHANGE",
        "issue": "Missing required form field",
        "recommendation": "Add email field to onboarding form",
        "affected_teams": ["Operations", "IT"],
        "business_benefit": "Eliminate manual re-entry, reduce errors, improve customer communication",
    },
    {
        "id": "PC-002",
        "query": "What process change is needed for the SAR filing workflow?",
        "query_detail": "Currently, we manually check for suspicious patterns. Should we be automating this?",
        "expected_route": "PROCESS_CHANGE",
        "issue": "Manual process that could be automated",
        "recommendation": "Implement automated SAR detection system with rule engine",
        "affected_teams": ["Compliance", "IT"],
        "business_benefit": "Reduce manual review time, improve detection accuracy, ensure timely filing",
    },
    {
        "id": "PC-003",
        "query": "How do we handle the problem of inconsistent complaint categorization across branches?",
        "expected_route": "PROCESS_CHANGE",
        "issue": "Inconsistent process implementation across locations",
        "recommendation": "Standardize complaint categorization with clear definitions and training",
        "affected_teams": ["Operations", "Compliance"],
        "business_benefit": "Improve reporting accuracy, enable trend analysis",
    },
    {
        "id": "PC-004",
        "query": "What if our system doesn't track the complaint 2-day acknowledgment deadline?",
        "expected_route": "PROCESS_CHANGE",
        "issue": "Missing system capability for deadline tracking",
        "recommendation": "Implement automated complaint acknowledgment workflow with deadline alerts",
        "affected_teams": ["IT", "Operations"],
        "business_benefit": "Eliminate missed deadlines, reduce regulatory risk",
    },
    {
        "id": "PC-005",
        "query": "How should we document our decision for a credit limit increase when our system doesn't have a decision rationale field?",
        "expected_route": "PROCESS_CHANGE",
        "issue": "Form/system field missing for required documentation",
        "recommendation": "Add decision rationale field to credit decision form",
        "affected_teams": ["IT", "Credit Operations"],
        "business_benefit": "Improve regulatory compliance, audit trail completeness",
    },
]


# ============================================================================
# POLICY_GUIDANCE Test Cases
# ============================================================================

POLICY_GUIDANCE_TESTS = [
    {
        "id": "PG-001",
        "query": "What are the requirements for identity verification of new customers?",
        "policy_ref": "KYC_POLICY_v2.1",
        "section": "2.1",
        "expected_elements": [
            "government-issued ID",
            "sanctions list cross-reference",
            "48 hours",
        ],
        "expected_route": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-002",
        "query": "What is the SAR content requirement?",
        "policy_ref": "AML_PROCEDURES_v1.3",
        "section": "4.2",
        "expected_elements": [
            "customer identification",
            "transaction details",
            "suspicious activity description",
            "ML/TF indicators",
        ],
        "expected_route": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-003",
        "query": "How should we handle complaints that involve discriminatory practice allegations?",
        "policy_ref": "COMPLAINT_HANDLING_v3.0",
        "section": "5.5",
        "expected_elements": [
            "escalate to Compliance Officer",
            "escalate to Legal Department",
            "fair lending regulations",
        ],
        "expected_route": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-004",
        "query": "What is required for Enhanced Due Diligence (EDD) for high-risk customers?",
        "policy_ref": "AML_PROCEDURES_v1.3",
        "section": "3.2",
        "expected_elements": [
            "source of funds",
            "business rationale",
            "references from other institutions",
            "enhanced monitoring",
        ],
        "expected_route": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-005",
        "query": "What should we do when a customer escalates their complaint and is dissatisfied with the resolution?",
        "policy_ref": "COMPLAINT_HANDLING_v3.0",
        "section": "6.1",
        "expected_elements": [
            "Branch Manager review",
            "10 business days",
            "alternative resolution",
            "regulatory complaint option",
        ],
        "expected_route": "POLICY_GUIDANCE",
    },
]


# ============================================================================
# HITL_ESCALATION Test Cases
# ============================================================================

HITL_ESCALATION_TESTS = [
    {
        "id": "HE-001",
        "query": "How should we handle cryptocurrency transactions for high-net-worth customers from politically sensitive jurisdictions?",
        "expected_route": "HITL_ESCALATION",
        "policy_gaps": [
            "Cryptocurrency transactions not explicitly addressed in AML policy",
            "High-risk jurisdiction EDD guidance incomplete for investment customers",
            "Beneficial ownership verification for complex crypto holdings unclear",
        ],
        "severity": "critical",
        "reason": "Multiple policy gaps and emerging regulatory area",
    },
    {
        "id": "HE-002",
        "query": "What if a customer disputes a complaint resolution after the escalation process and continues to insist they're right?",
        "expected_route": "HITL_ESCALATION",
        "policy_gaps": [
            "No guidance on second appeal or further escalation",
            "Process does not define when to offer arbitration",
            "Relationship between bank position and customer persistence not addressed",
        ],
        "severity": "warning",
        "reason": "Policy does not address multiple escalation attempts",
    },
    {
        "id": "HE-003",
        "query": "How do we handle beneficial ownership verification for a trust with 50+ beneficiaries where beneficial owners change frequently?",
        "expected_route": "HITL_ESCALATION",
        "policy_gaps": [
            "KYC policy addresses individual beneficial ownership but not complex trust structures",
            "No guidance on verification of changing beneficial ownership",
            "Practical procedures for high-volume beneficiary environments not specified",
        ],
        "severity": "critical",
        "reason": "Policy does not cover complex ownership structures adequately",
    },
    {
        "id": "HE-004",
        "query": "What is the appropriate credit limit for a startup with innovative business model but no historical financial data?",
        "expected_route": "HITL_ESCALATION",
        "policy_gaps": [
            "Credit limits policy based on historical financials; startups have none",
            "No guidance for DSCR calculation without historical data",
            "EDD requirements for novel business models not specified",
        ],
        "severity": "warning",
        "reason": "Credit scoring methodology not designed for startup profiles",
    },
    {
        "id": "HE-005",
        "query": "If we detect a possible structuring pattern but the customer claims legitimate business purpose for deposits, how do we proceed?",
        "expected_route": "HITL_ESCALATION",
        "policy_gaps": [
            "No clear threshold for 'legitimate business purpose' in structuring context",
            "Conflict between structuring rules and customer's stated intent not addressed",
            "Process for distinguishing structuring from coincidental deposit pattern unclear",
        ],
        "severity": "critical",
        "reason": "Policy gaps on structuring/intent distinction require expert judgment",
    },
]


# ============================================================================
# Test Runner
# ============================================================================

def run_epic1_tests():
    """Run comprehensive EPIC 1 test suite."""
    router = TriageRouter(verbose=False)
    
    print("\n" + "="*80)
    print("EPIC 1 TEST SUITE - Banking Knowledge Corpus & Process-vs-AI Assessment")
    print("="*80)
    
    all_results = {
        "DETERMINISTIC_RULE": [],
        "PROCESS_CHANGE": [],
        "POLICY_GUIDANCE": [],
        "HITL_ESCALATION": [],
    }
    
    # Test DETERMINISTIC_RULE
    print("\n" + "─"*80)
    print("DETERMINISTIC_RULE Test Cases (Fixed Thresholds & Rules)")
    print("─"*80)
    
    for test in DETERMINISTIC_RULE_TESTS:
        route, conf, reason = router.route(test["query"], test["snippets"])
        passed = route == test["expected_route"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected_route']} | Got: {route} (conf: {conf:.2f})")
        print(f"   Answer: {test['expected_answer']}")
        print(f"   Source: {test['policy_ref']} Section {test['section']}")
        
        all_results["DETERMINISTIC_RULE"].append({
            "id": test["id"],
            "passed": passed,
            "confidence": conf,
        })
    
    # Test PROCESS_CHANGE
    print("\n" + "─"*80)
    print("PROCESS_CHANGE Test Cases (Process Defects & Missing Fields)")
    print("─"*80)
    
    for test in PROCESS_CHANGE_TESTS:
        route, conf, reason = router.route(test["query"])
        passed = route == test["expected_route"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected_route']} | Got: {route} (conf: {conf:.2f})")
        print(f"   Issue: {test['issue']}")
        print(f"   Recommendation: {test['recommendation']}")
        print(f"   Affected: {', '.join(test['affected_teams'])}")
        
        all_results["PROCESS_CHANGE"].append({
            "id": test["id"],
            "passed": passed,
            "confidence": conf,
        })
    
    # Test POLICY_GUIDANCE
    print("\n" + "─"*80)
    print("POLICY_GUIDANCE Test Cases (Document-Grounded with Citations)")
    print("─"*80)
    
    for test in POLICY_GUIDANCE_TESTS:
        # Create dummy snippets that would be retrieved
        snippet = f"Information from {test['policy_ref']} Section {test['section']}"
        route, conf, reason = router.route(test["query"], [snippet])
        passed = route == test["expected_route"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected_route']} | Got: {route} (conf: {conf:.2f})")
        print(f"   Source: {test['policy_ref']} Section {test['section']}")
        print(f"   Key Elements: {', '.join(test['expected_elements'][:2])}...")
        
        all_results["POLICY_GUIDANCE"].append({
            "id": test["id"],
            "passed": passed,
            "confidence": conf,
        })
    
    # Test HITL_ESCALATION
    print("\n" + "─"*80)
    print("HITL_ESCALATION Test Cases (Ambiguous & Policy Gaps)")
    print("─"*80)
    
    for test in HITL_ESCALATION_TESTS:
        route, conf, reason = router.route(test["query"])
        passed = route == test["expected_route"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected_route']} | Got: {route} (conf: {conf:.2f})")
        print(f"   Severity: {test['severity']}")
        print(f"   Reason: {test['reason']}")
        print(f"   Gaps: {len(test['policy_gaps'])} identified")
        
        all_results["HITL_ESCALATION"].append({
            "id": test["id"],
            "passed": passed,
            "confidence": conf,
        })
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    total_passed = sum(
        1 for category in all_results.values()
        for result in category if result["passed"]
    )
    total_tests = sum(
        len(category) for category in all_results.values()
    )
    
    for route, results in all_results.items():
        passed = sum(1 for r in results if r["passed"])
        total = len(results)
        percentage = (passed / total * 100) if total > 0 else 0
        status = "✅" if passed == total else "⚠️ "
        print(f"{status} {route}: {passed}/{total} ({percentage:.0f}%)")
    
    print(f"\n📊 Overall: {total_passed}/{total_tests} tests passed ({total_passed/total_tests*100:.0f}%)")
    
    if total_passed == total_tests:
        print("\n🎉 ALL TESTS PASSED - Policy corpus is ready for EPIC 2!")
    else:
        print(f"\n⚠️  {total_tests - total_passed} tests require attention")
    
    print("\n" + "="*80 + "\n")
    
    return all_results


if __name__ == "__main__":
    results = run_epic1_tests()
