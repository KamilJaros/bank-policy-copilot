"""
Hybrid Routing Orchestrator - Integrates Deterministic and LLM-based routing.

The orchestrator:
1. First applies deterministic business logic (Gemini's production approach)
2. If no deterministic rule matches, falls back to pattern/retrieval-based routing
3. Maps both to the unified PolicyCopilotDecision schema

This combines:
- Deterministic robustness (no hallucinations for rule-based decisions)
- LLM flexibility (handles novel policy interpretation queries)
"""

from typing import Optional, List, Dict, Any
from datetime import datetime

try:
    from .business_params import (
        BusinessParameters,
        PolicyThresholds,
        RoutingContext,
        DeterministicDecision,
    )
    from .deterministic_router import DeterministicRoutingEngine
    from .schema import PolicyCopilotDecision, RoutePath, Citation, PolicyGap
except ImportError:
    from business_params import (
        BusinessParameters,
        PolicyThresholds,
        RoutingContext,
        DeterministicDecision,
    )
    from deterministic_router import DeterministicRoutingEngine
    from schema import PolicyCopilotDecision, RoutePath, Citation, PolicyGap


class HybridRoutingOrchestrator:
    """
    Main orchestrator that combines deterministic and LLM-based routing.
    
    Flow:
    1. Extract business parameters from query/context
    2. Try deterministic routing → if match, return PolicyCopilotDecision
    3. If no match, use pattern-based/LLM routing → map to PolicyCopilotDecision
    """
    
    def __init__(
        self,
        thresholds: Optional[PolicyThresholds] = None,
        verbose: bool = False
    ):
        """Initialize with policy thresholds and optional verbose logging."""
        self.thresholds = thresholds or PolicyThresholds()
        self.deterministic_engine = DeterministicRoutingEngine(self.thresholds)
        self.verbose = verbose
    
    def route_with_business_context(
        self,
        query: str,
        business_params: Optional[BusinessParameters] = None,
        applicable_policies: Optional[List[str]] = None,
        retrieved_snippets: Optional[List[str]] = None,
    ) -> PolicyCopilotDecision:
        """
        Route a query using both deterministic and LLM-based approaches.
        
        Args:
            query: Customer query or scenario description
            business_params: Optional business context (customer data, transaction details)
            applicable_policies: Optional list of policy sections that apply
            retrieved_snippets: Optional retrieved policy document snippets
        
        Returns:
            PolicyCopilotDecision ready for downstream processing
        """
        
        # Step 1: Prepare routing context
        if business_params is None:
            business_params = self._extract_business_params_from_query(query)
        
        routing_context = RoutingContext(
            business_params=business_params,
            policy_thresholds=self.thresholds,
            applicable_policies=applicable_policies or []
        )
        
        # Step 2: Try deterministic routing first (Gemini's production logic)
        deterministic_decision = self.deterministic_engine.route(routing_context)
        
        if deterministic_decision:
            if self.verbose:
                print(f"✓ Deterministic rule matched: {deterministic_decision.applicable_rule}")
            
            # Convert to PolicyCopilotDecision
            return self._deterministic_to_policy_decision(
                query,
                deterministic_decision,
                routing_context,
                retrieved_snippets
            )
        
        # Step 3: Fallback to LLM/pattern-based routing
        if self.verbose:
            print("→ No deterministic rule matched, using pattern/LLM routing")
        
        return self._llm_based_routing(
            query,
            routing_context,
            retrieved_snippets
        )
    
    # ========================================================================
    # Deterministic → PolicyCopilotDecision Conversion
    # ========================================================================
    
    def _deterministic_to_policy_decision(
        self,
        query: str,
        deterministic_decision: DeterministicDecision,
        routing_context: RoutingContext,
        retrieved_snippets: Optional[List[str]] = None
    ) -> PolicyCopilotDecision:
        """Convert deterministic engine output to PolicyCopilotDecision."""
        
        # Map deterministic action to routing path
        route_map = {
            "APPROVE": "DETERMINISTIC_RULE",
            "ESCALATE": "HITL_ESCALATION",
            "REQUIRE_DOCUMENT_UPDATE": "DETERMINISTIC_RULE",
            "BLOCK": "DETERMINISTIC_RULE",
            "REVIEW_REQUIRED": "HITL_ESCALATION",
        }
        
        route: RoutePath = route_map.get(deterministic_decision.action, "HITL_ESCALATION")
        
        return PolicyCopilotDecision(
            route=route,
            answer=deterministic_decision.reason,
            citations=self._extract_citations_from_snippets(
                retrieved_snippets,
                deterministic_decision.affected_policy_sections
            ),
            policy_gaps=[],
            process_improvement=None,
            confidence=0.95,  # High confidence for deterministic decisions
            reasoning=f"Deterministic rule: {deterministic_decision.applicable_rule}",
            escalation_required=(route == "HITL_ESCALATION"),
            escalation_reason=deterministic_decision.reason if route == "HITL_ESCALATION" else None,
            generated_at=datetime.utcnow().replace(tzinfo=None).isoformat() + "Z",
            # Hybrid fields
            matched_policy_hint=", ".join(deterministic_decision.affected_policy_sections) if deterministic_decision.affected_policy_sections else None,
            rationale_detailed=deterministic_decision.reason,
            business_params_applied=routing_context.business_params.model_dump(exclude_none=True)
        )
    
    # ========================================================================
    # LLM-based Routing (Fallback)
    # ========================================================================
    
    def _llm_based_routing(
        self,
        query: str,
        routing_context: RoutingContext,
        retrieved_snippets: Optional[List[str]] = None
    ) -> PolicyCopilotDecision:
        """
        Fallback to LLM-based routing when no deterministic rule matches.
        
        In a real system, this would call an LLM for routing decision.
        For now, uses simple heuristics.
        """
        
        # Simple heuristic: if we have good snippets, suggest POLICY_GUIDANCE
        route: RoutePath = "HITL_ESCALATION"
        confidence = 0.5
        
        if retrieved_snippets:
            # Count term overlap
            query_terms = set(query.lower().split())
            snippet_text = " ".join(retrieved_snippets).lower()
            overlap = sum(1 for term in query_terms if term in snippet_text) / len(query_terms) if query_terms else 0
            
            if overlap > 0.4:
                route = "POLICY_GUIDANCE"
                confidence = 0.7
            elif overlap > 0.2:
                route = "POLICY_GUIDANCE"
                confidence = 0.5
        
        return PolicyCopilotDecision(
            route=route,
            answer=f"Query requires {'manual review' if route == 'HITL_ESCALATION' else 'policy guidance review'}. Policy sections that may apply: {', '.join(routing_context.applicable_policies)}",
            citations=self._extract_citations_from_snippets(retrieved_snippets, routing_context.applicable_policies),
            policy_gaps=[],
            process_improvement=None,
            confidence=confidence,
            reasoning=f"LLM-based routing fallback (snippet overlap score: {confidence:.2f})",
            escalation_required=(route == "HITL_ESCALATION"),
            escalation_reason="No deterministic rule applied; requires manual review or LLM interpretation",
            generated_at=datetime.utcnow().replace(tzinfo=None).isoformat() + "Z",
            # Hybrid fields
            matched_policy_hint=routing_context.applicable_policies[0] if routing_context.applicable_policies else None,
            rationale_detailed="Query did not match any deterministic business rule",
            business_params_applied=routing_context.business_params.model_dump(exclude_none=True)
        )
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    def _extract_business_params_from_query(self, query: str) -> BusinessParameters:
        """
        Extract business parameters from free-text query.
        
        In a real system, this would use NER or structured extraction.
        For now, returns a default.
        """
        return BusinessParameters()
    
    def _extract_citations_from_snippets(
        self,
        snippets: Optional[List[str]],
        policy_sections: Optional[List[str]]
    ) -> List[Citation]:
        """Create Citation objects from retrieved snippets and policy sections."""
        
        if not snippets or not policy_sections:
            return []
        
        citations = []
        for i, snippet in enumerate(snippets[:3]):  # Limit to first 3
            if i < len(policy_sections):
                # Parse policy section reference (e.g., "POL-KYC-001 § 2.2")
                section_parts = policy_sections[i].split(" § ")
                doc_id = section_parts[0] if section_parts else "UNKNOWN"
                section = section_parts[1] if len(section_parts) > 1 else "UNKNOWN"
                
                citations.append(Citation(
                    doc_id=doc_id,
                    section=section,
                    section_title=f"Policy Section {section}",
                    version="1.0",
                    effective_date="2024-01-01",
                    text=snippet[:200] + "..." if len(snippet) > 200 else snippet
                ))
        
        return citations


# ============================================================================
# Example Usage
# ============================================================================

if __name__ == "__main__":
    from business_params import KYCStatus
    
    # Example 1: Expired KYC (deterministic)
    print("=== Example 1: Expired KYC (Deterministic) ===")
    
    orchestrator = HybridRoutingOrchestrator(verbose=True)
    
    decision = orchestrator.route_with_business_context(
        query="What should we do about this customer's expired KYC?",
        business_params=BusinessParameters(
            customer_segment="retail",
            kyc_status=KYCStatus.EXPIRED,
            kyc_expiry_date="2023-12-15",
        ),
        applicable_policies=["POL-KYC-001 § 2.2"]
    )
    
    print(f"Route: {decision.route}")
    print(f"Confidence: {decision.confidence}")
    print(f"Answer: {decision.answer}")
    print()
    
    # Example 2: Ambiguous query (LLM routing)
    print("=== Example 2: Ambiguous Query (LLM Routing) ===")
    
    decision2 = orchestrator.route_with_business_context(
        query="How should we handle customer data privacy in our processes?",
        business_params=BusinessParameters(),
        retrieved_snippets=[
            "Policy requires encryption of customer PII at rest and in transit."
        ]
    )
    
    print(f"Route: {decision2.route}")
    print(f"Confidence: {decision2.confidence}")
    print(f"Answer: {decision2.answer}")
