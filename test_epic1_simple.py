#!/usr/bin/env python3
"""
Simplified EPIC 1 test runner - direct execution without pytest
Tests the triage router with real banking scenarios
"""

import sys
sys.path.insert(0, '.')

from src.triage.router import TriageRouter


# ============================================================================
# DETERMINISTIC_RULE Test Cases
# ============================================================================

DETERMINISTIC_RULE_TESTS = [
    {
        "id": "DR-001",
        "query": "What is the maximum response time for a complaint?",
        "snippets": ["All complaints must receive a substantive response within 30 calendar days of receipt"],
        "expected": "DETERMINISTIC_RULE",
    },
    {
        "id": "DR-002",
        "query": "What is the SAR filing deadline?",
        "snippets": ["A SAR must be filed within 30 calendar days of detection"],
        "expected": "DETERMINISTIC_RULE",
    },
    {
        "id": "DR-003",
        "query": "What is the structuring alert threshold in dollars?",
        "snippets": ["Deposits totaling $10,000 or more in a 24-hour period trigger structuring alert"],
        "expected": "DETERMINISTIC_RULE",
    },
    {
        "id": "DR-004",
        "query": "What credit limit can someone with a 750+ credit score get automatically?",
        "snippets": ["Credit Score 750+ (Excellent): Minimum Limit $5,000, Maximum Limit $50,000, Approval Authority Automated"],
        "expected": "DETERMINISTIC_RULE",
    },
    {
        "id": "DR-005",
        "query": "What is the CTR filing threshold?",
        "snippets": ["CTRs must be filed for cash transactions of exactly $10,000 or more in a single transaction"],
        "expected": "DETERMINISTIC_RULE",
    },
]

# ============================================================================
# PROCESS_CHANGE Test Cases
# ============================================================================

PROCESS_CHANGE_TESTS = [
    {
        "id": "PC-001",
        "query": "How should we handle customers requesting to add their email address if the form doesn't have an email field?",
        "snippets": [],
        "expected": "PROCESS_CHANGE",
    },
    {
        "id": "PC-002",
        "query": "What process change is needed for the SAR filing workflow? Currently, we manually check for suspicious patterns.",
        "snippets": [],
        "expected": "PROCESS_CHANGE",
    },
    {
        "id": "PC-003",
        "query": "How do we handle the problem of inconsistent complaint categorization across branches?",
        "snippets": [],
        "expected": "PROCESS_CHANGE",
    },
    {
        "id": "PC-004",
        "query": "What if our system doesn't track the complaint 2-day acknowledgment deadline?",
        "snippets": [],
        "expected": "PROCESS_CHANGE",
    },
    {
        "id": "PC-005",
        "query": "How should we document our decision for a credit limit increase when our system doesn't have a decision rationale field?",
        "snippets": [],
        "expected": "PROCESS_CHANGE",
    },
]

# ============================================================================
# POLICY_GUIDANCE Test Cases
# ============================================================================

POLICY_GUIDANCE_TESTS = [
    {
        "id": "PG-001",
        "query": "What are the requirements for identity verification of new customers?",
        "snippets": [
            "Organizations must verify identity through government-issued ID",
            "Must cross-reference against sanctions lists",
            "Verification must be completed within 48 hours"
        ],
        "expected": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-002",
        "query": "What is the SAR content requirement?",
        "snippets": [
            "SAR must include customer identification",
            "SAR must include transaction details and suspicious activity description",
            "SAR must include money laundering and terrorist financing indicators"
        ],
        "expected": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-003",
        "query": "How should we handle complaints that involve discriminatory practice allegations?",
        "snippets": [
            "Escalate to Compliance Officer",
            "Escalate to Legal Department",
            "Review for fair lending regulation compliance"
        ],
        "expected": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-004",
        "query": "What is required for Enhanced Due Diligence (EDD) for high-risk customers?",
        "snippets": [
            "EDD requires verification of source of funds",
            "EDD requires business rationale",
            "EDD requires references from other institutions",
            "EDD requires enhanced ongoing monitoring"
        ],
        "expected": "POLICY_GUIDANCE",
    },
    {
        "id": "PG-005",
        "query": "What should we do when a customer escalates their complaint and is dissatisfied with the resolution?",
        "snippets": [
            "Branch Manager should review the complaint",
            "Response within 10 business days",
            "Offer alternative resolution options",
            "Inform customer of regulatory complaint option"
        ],
        "expected": "POLICY_GUIDANCE",
    },
]

# ============================================================================
# HITL_ESCALATION Test Cases
# ============================================================================

HITL_ESCALATION_TESTS = [
    {
        "id": "HE-001",
        "query": "How should we handle cryptocurrency transactions for high-net-worth customers from politically sensitive jurisdictions?",
        "snippets": [],
        "expected": "HITL_ESCALATION",
        "reason": "Cryptocurrency transactions not explicitly addressed in policy"
    },
    {
        "id": "HE-002",
        "query": "What if a customer disputes a complaint resolution after the escalation process and continues to insist they're right?",
        "snippets": [],
        "expected": "HITL_ESCALATION",
        "reason": "Policy does not address multiple escalation attempts"
    },
    {
        "id": "HE-003",
        "query": "How do we handle beneficial ownership verification for a trust with 50+ beneficiaries where beneficial owners change frequently?",
        "snippets": [],
        "expected": "HITL_ESCALATION",
        "reason": "Policy does not cover complex ownership structures adequately"
    },
    {
        "id": "HE-004",
        "query": "What is the appropriate credit limit for a startup with innovative business model but no historical financial data?",
        "snippets": [],
        "expected": "HITL_ESCALATION",
        "reason": "Credit scoring methodology not designed for startup profiles"
    },
    {
        "id": "HE-005",
        "query": "If we detect a possible structuring pattern but the customer claims legitimate business purpose for deposits, how do we proceed?",
        "snippets": [],
        "expected": "HITL_ESCALATION",
        "reason": "Policy gaps on structuring/intent distinction require expert judgment"
    },
]


# ============================================================================
# Test Runner
# ============================================================================

def run_tests():
    """Run all tests."""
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
        route, conf, reason = router.route(test["query"], test["snippets"] if test["snippets"] else None)
        passed = route == test["expected"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected']} | Got: {route} (conf: {conf:.2f})")
        
        all_results["DETERMINISTIC_RULE"].append({"id": test["id"], "passed": passed})
    
    # Test PROCESS_CHANGE
    print("\n" + "─"*80)
    print("PROCESS_CHANGE Test Cases (Process Defects & Missing Fields)")
    print("─"*80)
    
    for test in PROCESS_CHANGE_TESTS:
        route, conf, reason = router.route(test["query"], test["snippets"] if test["snippets"] else None)
        passed = route == test["expected"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected']} | Got: {route} (conf: {conf:.2f})")
        
        all_results["PROCESS_CHANGE"].append({"id": test["id"], "passed": passed})
    
    # Test POLICY_GUIDANCE
    print("\n" + "─"*80)
    print("POLICY_GUIDANCE Test Cases (Document-Grounded with Citations)")
    print("─"*80)
    
    for test in POLICY_GUIDANCE_TESTS:
        route, conf, reason = router.route(test["query"], test["snippets"])
        passed = route == test["expected"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected']} | Got: {route} (conf: {conf:.2f})")
        
        all_results["POLICY_GUIDANCE"].append({"id": test["id"], "passed": passed})
    
    # Test HITL_ESCALATION
    print("\n" + "─"*80)
    print("HITL_ESCALATION Test Cases (Ambiguous & Policy Gaps)")
    print("─"*80)
    
    for test in HITL_ESCALATION_TESTS:
        route, conf, reason = router.route(test["query"], test["snippets"] if test["snippets"] else None)
        passed = route == test["expected"]
        status = "✅" if passed else "❌"
        
        print(f"\n{status} {test['id']}: {test['query'][:60]}...")
        print(f"   Expected: {test['expected']} | Got: {route} (conf: {conf:.2f})")
        
        all_results["HITL_ESCALATION"].append({"id": test["id"], "passed": passed})
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    total_passed = sum(
        1 for category in all_results.values()
        for result in category if result["passed"]
    )
    total_tests = sum(len(category) for category in all_results.values())
    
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
    
    return total_passed == total_tests


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
