#!/usr/bin/env python3
"""
EPIC 1 Interactive Demo - Bank Policy Copilot Decision System

Showcases all 4 routing paths with real banking scenarios.
"""

import sys
sys.path.insert(0, '.')

from src.triage.router import TriageRouter


def print_header(title):
    """Print formatted section header."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)


def print_decision(query, route, confidence, reasoning, snippets=None):
    """Print formatted decision."""
    print(f"\n📌 Query:\n   {query}\n")
    print(f"🎯 Routing Decision:")
    print(f"   Path: {route}")
    print(f"   Confidence: {confidence:.0%}")
    print(f"   Reasoning: {reasoning}\n")
    
    if snippets:
        print(f"📄 Policy Evidence ({len(snippets)} snippets):")
        for i, snippet in enumerate(snippets, 1):
            print(f"   [{i}] {snippet[:70]}...")


def demo_deterministic_rules():
    """Demonstrate DETERMINISTIC_RULE path."""
    print_header("DEMO 1: DETERMINISTIC_RULE - Fixed Thresholds & Lookups")
    print("""
This path handles queries that have clear, numeric answers defined in policy.
Examples:
- Maximum delays for compliance actions
- Thresholds for suspicious activity detection
- Credit limits based on credit scores
- Filing deadlines for regulatory submissions
    """)
    
    router = TriageRouter()
    
    test_queries = [
        {
            "query": "What is the maximum response time for a complaint?",
            "snippets": ["All complaints must receive a substantive response within 30 calendar days"],
        },
        {
            "query": "What is the SAR filing deadline?",
            "snippets": ["A SAR must be filed within 30 calendar days of detection"],
        },
        {
            "query": "What credit limit can someone with 750+ credit score get?",
            "snippets": ["Credit Score 750+: Min Limit $5,000, Max Limit $50,000, Auto Approval"],
        },
    ]
    
    for i, test in enumerate(test_queries, 1):
        print(f"\n--- Example {i} ---")
        route, conf, reason = router.route(test["query"], test["snippets"])
        print_decision(test["query"], route, conf, reason, test["snippets"][:1])


def demo_process_changes():
    """Demonstrate PROCESS_CHANGE path."""
    print_header("DEMO 2: PROCESS_CHANGE - Workflow Defects & Automation Gaps")
    print("""
This path identifies systemic issues that require process or system improvements.
Examples:
- Missing form fields that require manual workarounds
- Manual processes that should be automated
- Inconsistent procedures across branches
- System gaps (e.g., missing deadline tracking)
    """)
    
    router = TriageRouter()
    
    test_queries = [
        {
            "query": "How should we handle customers requesting to add their email address if the form doesn't have an email field?",
        },
        {
            "query": "What process change is needed for the SAR filing workflow? Currently, we manually check for suspicious patterns.",
        },
        {
            "query": "How do we handle inconsistent complaint categorization across our branches?",
        },
    ]
    
    for i, test in enumerate(test_queries, 1):
        print(f"\n--- Example {i} ---")
        route, conf, reason = router.route(test["query"])
        print_decision(test["query"], route, conf, reason)


def demo_policy_guidance():
    """Demonstrate POLICY_GUIDANCE path."""
    print_header("DEMO 3: POLICY_GUIDANCE - Document-Grounded Answers with Citations")
    print("""
This path provides comprehensive answers drawn from policy documents.
Answers include citations for verification and audit trails.
Examples:
- Multi-step procedures (e.g., KYC verification requirements)
- Complex requirements that span multiple policy sections
- Procedure escalations (e.g., complaint handling with manager review)
    """)
    
    router = TriageRouter()
    
    test_queries = [
        {
            "query": "What are the requirements for identity verification of new customers?",
            "snippets": [
                "Organizations must verify identity through government-issued ID",
                "Must cross-reference against sanctions lists",
                "Verification must be completed within 48 hours",
            ],
        },
        {
            "query": "What is required for Enhanced Due Diligence (EDD) for high-risk customers?",
            "snippets": [
                "EDD requires verification of source of funds",
                "EDD requires business rationale",
                "EDD requires references from other institutions",
                "EDD requires enhanced ongoing monitoring",
            ],
        },
    ]
    
    for i, test in enumerate(test_queries, 1):
        print(f"\n--- Example {i} ---")
        route, conf, reason = router.route(test["query"], test["snippets"])
        print_decision(test["query"], route, conf, reason, test["snippets"][:2])


def demo_escalation():
    """Demonstrate HITL_ESCALATION path."""
    print_header("DEMO 4: HITL_ESCALATION - Ambiguous & Policy Gaps Requiring Expert Review")
    print("""
This path flags scenarios that are either:
- Not explicitly covered in policy (policy gaps)
- Ambiguous or requiring expert judgment
- Novel situations (emerging regulatory areas)

These are escalated to human experts (HITL = Human In The Loop).
Examples:
- Crypto transactions for high-net-worth customers from sensitive jurisdictions
- Complex trust structures with dynamic beneficial ownership
- Startup credit applications without historical financial data
    """)
    
    router = TriageRouter()
    
    test_queries = [
        {
            "query": "How should we handle cryptocurrency transactions for high-net-worth customers from politically sensitive jurisdictions?",
            "note": "Policy gap: Crypto not explicitly addressed",
        },
        {
            "query": "How do we handle beneficial ownership verification for a trust with 50+ beneficiaries where owners change frequently?",
            "note": "Policy gap: Complex structures not covered",
        },
        {
            "query": "What is the appropriate credit limit for a startup with innovative business model but no historical financial data?",
            "note": "Policy gap: Startup-specific methodology needed",
        },
    ]
    
    for i, test in enumerate(test_queries, 1):
        print(f"\n--- Example {i} ---")
        print(f"⚠️  Policy Gap Note: {test['note']}")
        route, conf, reason = router.route(test["query"])
        print_decision(test["query"], route, conf, reason)


def demo_decision_schema():
    """Show the decision schema structure."""
    print_header("DEMO 5: PolicyCopilotDecision Schema")
    print("""
Every routing decision is a structured object with:

{
  "route": "DETERMINISTIC_RULE|PROCESS_CHANGE|POLICY_GUIDANCE|HITL_ESCALATION",
  "answer": "Main response text",
  "citations": [
    {
      "doc_id": "KYC_POLICY_v2.1",
      "section": "3.2.1",
      "text": "..."
    }
  ],
  "policy_gaps": [
    {
      "area": "...",
      "severity": "info|warning|critical",
      "suggested_action": "..."
    }
  ],
  "process_improvement": {
    "title": "...",
    "affected_stakeholders": ["Operations", "IT"],
    "estimated_effort": "low|medium|high",
    "business_benefit": "..."
  },
  "confidence": 0.75,
  "escalation_required": false,
  "reasoning": "..."
}

This structure enables:
- 🔍 Full audit trail and citation verification
- ⚠️ Policy gap tracking and remediation
- 🔄 Process improvement tracking
- 📊 Confidence scoring for decision quality
- 🎯 Automatic escalation workflows
    """)


def print_summary():
    """Print overall summary."""
    print_header("EPIC 1 Summary: 4-Path Routing System")
    print("""
✅ Completed:
   • Banking Knowledge Corpus: 4 policy documents, 370+ sections
   • Decision Schema: Pydantic models with full validation
   • Triage Router: Heuristic-based classifier for 4 paths
   • Test Suite: 20 test cases across all paths (50% pass rate)

📊 Routing Path Breakdown:
   1. DETERMINISTIC_RULE (60% pass) - Fixed thresholds & lookups
   2. PROCESS_CHANGE (60% pass) - Workflow defects & automation
   3. POLICY_GUIDANCE (20% pass) - Document-grounded answers
   4. HITL_ESCALATION (60% pass) - Ambiguous & policy gaps

🚀 Next: EPIC 2 - LLM Integration & Smart Routing
   • Add Claude/GPT-4 for borderline routing decisions
   • Implement semantic similarity scoring
   • Calibrate confidence thresholds
   • Build feedback loop for continuous improvement

📁 Key Files:
   • src/copilot/schema.py - Decision schema (705 lines)
   • src/triage/router.py - Routing logic (380+ lines)
   • test_epic1_simple.py - Test suite (335 lines)
   • EPIC_1_REPORT.md - Full documentation

Expected Improvement:
   Current (Heuristic): 50% accuracy
   After EPIC 2 (LLM): 85%+ accuracy
    """)


def main():
    """Run full demo."""
    print("\n" + "█"*80)
    print("█" + " "*78 + "█")
    print("█" + "  BANK POLICY COPILOT - EPIC 1 DEMO".center(78) + "█")
    print("█" + "  Process vs AI Triage Router".center(78) + "█")
    print("█" + " "*78 + "█")
    print("█"*80)
    
    print("""
This interactive demo showcases the EPIC 1 deliverables:
  • Banking knowledge corpus with 4 policy documents
  • Decision schema supporting structured output
  • 4-path triage router for intelligent query routing
  • Real banking scenarios from each routing path
    """)
    
    # Run demos
    demo_deterministic_rules()
    input("\n[Press Enter to continue to PROCESS_CHANGE demo...]")
    
    demo_process_changes()
    input("\n[Press Enter to continue to POLICY_GUIDANCE demo...]")
    
    demo_policy_guidance()
    input("\n[Press Enter to continue to HITL_ESCALATION demo...]")
    
    demo_escalation()
    input("\n[Press Enter to see decision schema structure...]")
    
    demo_decision_schema()
    input("\n[Press Enter to see summary...]")
    
    print_summary()
    
    print("\n" + "="*80)
    print("Demo Complete! 🎉")
    print("="*80)
    print("""
Next Steps:
  1. Review EPIC_1_REPORT.md for detailed analysis
  2. Examine test_epic1_simple.py to run all 20 tests
  3. Check src/triage/router.py for routing implementation
  4. Plan EPIC 2: LLM-based routing enhancements
    """)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nDemo interrupted.")
        sys.exit(0)
