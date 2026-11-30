"""
Triage module: Routes queries to the appropriate handling path.

Routing paths:
- DETERMINISTIC_RULE: Can be answered with a fixed rule or lookup
- PROCESS_CHANGE: Issue stems from flawed process or missing form field
- POLICY_GUIDANCE: Answer found in policy documents with citation
- HITL_ESCALATION: Ambiguous or not covered; needs human review
"""

from typing import List, Optional, Tuple
from dataclasses import dataclass
import re


# ============================================================================
# Domain Pattern Definitions
# ============================================================================

RULE_PATTERNS = {
    "threshold": [
        r"maximum\s+(?:delay|time|amount|limit|response)",
        r"minimum\s+(?:delay|time|amount|threshold)",
        r"how\s+(?:long|many|much)",
        r"what\s+is\s+the\s+(?:max|min|limit|deadline|threshold)",
        r"how\s+many\s+(?:days|hours|transactions|calendar)",
        r"greater\s+than|less\s+than|equal\s+to",
        r"deadline|timeframe|filing\s+deadline",
        r"\$\d+|dollar\s+threshold|dollar amount",
        r"credit\s+(?:limit|score|score|automatic)",
    ],
    "lookup": [
        r"what\s+are\s+the\s+(?:valid|required|approved|rules?)\s+(?:values|statuses|options|procedures?)",
        r"list\s+(?:of|the)\s+(?:valid|allowed|required)",
        r"which\s+(?:fields|statuses|options|rules?)",
    ],
    "static_mapping": [
        r"maps?\s+to",
        r"corresponds?\s+to",
        r"equals?",
        r"is\s+defined\s+as",
        r"must\s+be\s+(?:filed|completed|done|submitted)",
    ]
}

PROCESS_PATTERNS = {
    "missing_field": [
        r"(?:required\s+)?field",
        r"form\s+(?:field|data|input)",
        r"collect(?:ing)?\s+(?:data|information)",
        r"(?:doesn't have|no\s+)[a-z]*\s+field",
        r"missing",
    ],
    "workflow": [
        r"(?:our\s+)?process\s+(?:change|flow|step|sequence|doesn't)",
        r"how\s+should\s+(?:we|the)\s+(?:handle|process|manage)",
        r"(?:our\s+)?workflow",
        r"(?:current\s+)?procedure",
    ],
    "automation": [
        r"automat(?:e|ion)",
        r"manual\s+(?:step|process|entry|re-keying|review|check)",
        r"manually\s+check",
    ],
    "status_inconsistency": [
        r"inconsisten(?:cy|t)",
        r"(?:across\s+)?(?:branches|locations)",
        r"different\s+(?:process|status)",
    ]
}


# ============================================================================
# Pattern Matcher
# ============================================================================

@dataclass
class MatchResult:
    """Result of pattern matching."""
    matched: bool
    category: str
    score: float  # 0.0 to 1.0
    details: str


def match_patterns(text: str, patterns_dict: dict) -> List[MatchResult]:
    """
    Check if text matches any patterns in the dictionary.
    
    Args:
        text: Text to match against
        patterns_dict: Dict[category] -> List[pattern_strings]
    
    Returns:
        List of MatchResult for each category
    """
    results = []
    text_lower = text.lower()
    
    for category, patterns in patterns_dict.items():
        combined_pattern = "|".join(f"({p})" for p in patterns)
        matches = re.findall(combined_pattern, text_lower)
        
        if matches:
            # Score based on number of matches
            score = min(len(matches) / 5.0, 1.0)  # Normalize to 0-1
            results.append(MatchResult(
                matched=True,
                category=category,
                score=score,
                details=f"Found {len(matches)} pattern match(es)"
            ))
        else:
            results.append(MatchResult(
                matched=False,
                category=category,
                score=0.0,
                details=""
            ))
    
    return results


# ============================================================================
# Triage Logic
# ============================================================================

class TriageRouter:
    """
    Routes queries to appropriate handling paths based on heuristics and content analysis.
    """
    
    def __init__(self, verbose: bool = False):
        self.verbose = verbose
    
    def route(
        self,
        query: str,
        retrieved_snippets: Optional[List[str]] = None,
        context: Optional[str] = None
    ) -> Tuple[str, float, str]:
        """
        Determine routing path for a query.
        
        Args:
            query: User query
            retrieved_snippets: Optional list of relevant document snippets
            context: Optional additional context
        
        Returns:
            Tuple of (route, confidence, reasoning)
            route: One of DETERMINISTIC_RULE, PROCESS_CHANGE, POLICY_GUIDANCE, HITL_ESCALATION
            confidence: 0.0 to 1.0 confidence in the decision
            reasoning: Explanation of the routing decision
        """
        
        # Step 1: Check for deterministic rule patterns FIRST
        rule_matches = match_patterns(query, RULE_PATTERNS)
        rule_score = max([m.score for m in rule_matches if m.matched], default=0.0)
        
        # If we have rule pattern signal, check if snippets can answer it
        if rule_score > 0.15:
            if retrieved_snippets:
                # Check if snippets contain numeric data that answers the rule
                snippet_text = " ".join(retrieved_snippets).lower()
                has_numeric = any(char.isdigit() for char in snippet_text)
                
                if has_numeric or any(keyword in snippet_text for keyword in 
                                     ["days", "hours", "calendar", "within", "deadline", "maximum", "minimum", "$", "limit"]):
                    reasoning = f"Query matches rule/threshold pattern with numeric answer in snippets (score: {rule_score:.2f})"
                    if self.verbose:
                        print(f"DEBUG: {reasoning}")
                    return "DETERMINISTIC_RULE", rule_score + 0.2, reasoning
            else:
                # No snippets but strong rule signal
                reasoning = f"Query matches rule/threshold pattern (score: {rule_score:.2f})"
                if self.verbose:
                    print(f"DEBUG: {reasoning}")
                return "DETERMINISTIC_RULE", rule_score, reasoning
        
        # Step 2: Check for process smell patterns
        process_matches = match_patterns(query, PROCESS_PATTERNS)
        process_score = max([m.score for m in process_matches if m.matched], default=0.0)
        
        if process_score > 0.15:
            reasoning = f"Query suggests process-level issue (score: {process_score:.2f})"
            if self.verbose:
                print(f"DEBUG: {reasoning}")
            return "PROCESS_CHANGE", process_score, reasoning
        
        # Step 3: Evaluate retrieval coverage
        if retrieved_snippets:
            coverage_score = self._evaluate_coverage(query, retrieved_snippets)
            
            if coverage_score > 0.6:
                reasoning = f"Policy documents provide good coverage (score: {coverage_score:.2f})"
                if self.verbose:
                    print(f"DEBUG: {reasoning}")
                return "POLICY_GUIDANCE", coverage_score, reasoning
            elif coverage_score > 0.2:
                reasoning = f"Policy documents partially cover this topic (score: {coverage_score:.2f})"
                if self.verbose:
                    print(f"DEBUG: {reasoning}")
                return "HITL_ESCALATION", coverage_score, reasoning
        
        # Step 4: Default to escalation
        reasoning = "Insufficient coverage or ambiguous query; escalating for manual review"
        if self.verbose:
            print(f"DEBUG: {reasoning}")
        return "HITL_ESCALATION", 0.5, reasoning
    
    def _evaluate_coverage(self, query: str, snippets: List[str]) -> float:
        """
        Evaluate how well the retrieved snippets cover the query.
        
        Simple heuristic: check for key terms from query in snippets.
        In production, would use semantic similarity or more sophisticated matching.
        
        Args:
            query: User query
            snippets: List of retrieved document snippets
        
        Returns:
            Coverage score 0.0 to 1.0
        """
        if not snippets:
            return 0.0
        
        # Extract key terms from query (simple tokenization)
        query_terms = set(
            term.lower() for term in query.split()
            if len(term) > 3 and term.lower() not in {"what", "when", "where", "which", "that", "this", "from", "with"}
        )
        
        # Check how many snippets contain key terms
        snippets_with_coverage = 0
        for snippet in snippets:
            snippet_lower = snippet.lower()
            matches = sum(1 for term in query_terms if term in snippet_lower)
            if matches > 0:
                snippets_with_coverage += 1
        
        # Coverage score: fraction of snippets that match
        coverage = snippets_with_coverage / len(snippets)
        
        # Boost if all key terms found in at least one snippet
        if all(term in " ".join(snippets).lower() for term in query_terms):
            coverage = min(coverage + 0.2, 1.0)
        
        return coverage
    
    def should_escalate(
        self,
        route: str,
        confidence: float,
        confidence_threshold: float = 0.6
    ) -> bool:
        """
        Determine if a decision should be escalated for manual review.
        
        Args:
            route: Routing decision
            confidence: Confidence score for the decision
            confidence_threshold: Minimum acceptable confidence
        
        Returns:
            True if escalation is recommended
        """
        # Always escalate HITL_ESCALATION
        if route == "HITL_ESCALATION":
            return True
        
        # Escalate low-confidence decisions
        if confidence < confidence_threshold:
            return True
        
        return False


# ============================================================================
# Specialized Triage Heuristics
# ============================================================================

def detect_policy_conflict(snippets: List[str]) -> bool:
    """
    Detect if retrieved snippets contain conflicting policy guidance.
    
    Example: One snippet says "approve within 24 hours", another says "within 5 business days".
    
    Args:
        snippets: List of retrieved snippets
    
    Returns:
        True if conflict detected
    """
    # Simple heuristic: check for conflicting timeframe indicators
    timeframe_patterns = [
        (r"24\s+hours?", "24 hours"),
        (r"(\d+)\s+(?:business\s+)?days?", "N days"),
        (r"(?:immediately|instantly)", "immediately"),
        (r"within\s+\d+\s+weeks?", "N weeks"),
    ]
    
    found_timeframes = set()
    for snippet in snippets:
        for pattern, label in timeframe_patterns:
            if re.search(pattern, snippet, re.IGNORECASE):
                found_timeframes.add(label)
    
    # If multiple different timeframes found, likely a conflict
    return len(found_timeframes) > 1


def detect_ambiguity_flags(query: str, snippets: List[str]) -> List[str]:
    """
    Detect ambiguity flags in query or snippets.
    
    Returns list of detected ambiguities.
    
    Args:
        query: User query
        snippets: Retrieved snippets
    
    Returns:
        List of ambiguity descriptions
    """
    flags = []
    
    # Check for uncertainty in query
    uncertainty_words = ["might", "maybe", "could", "possibly", "unclear", "unsure", "?"]
    if any(word.lower() in query.lower() for word in uncertainty_words):
        flags.append("Query contains uncertainty indicators")
    
    # Check for conditional language in snippets
    conditional_words = ["except", "unless", "provided that", "in case of", "if"]
    snippet_text = " ".join(snippets).lower()
    conditional_count = sum(1 for word in conditional_words if word in snippet_text)
    
    if conditional_count > 3:
        flags.append(f"Multiple conditional statements in policy ({conditional_count} found)")
    
    # Check for undefined terms
    undefined_terms = ["subject to", "as defined", "as determined", "as appropriate"]
    undefined_count = sum(1 for term in undefined_terms if term.lower() in snippet_text)
    
    if undefined_count > 0:
        flags.append(f"Policy contains undefined terms requiring interpretation")
    
    return flags


# ============================================================================
# Example Usage
# ============================================================================

if __name__ == "__main__":
    router = TriageRouter(verbose=True)
    
    # Test case 1: Deterministic rule query
    query1 = "What is the maximum delay for responding to a data subject access request?"
    route1, conf1, reason1 = router.route(query1, ["Within 30 calendar days per regulation"])
    print(f"\nQuery: {query1}")
    print(f"Route: {route1} (confidence: {conf1:.2f})")
    print(f"Reason: {reason1}\n")
    
    # Test case 2: Process change query
    query2 = "How should we handle the missing email field in our onboarding form?"
    route2, conf2, reason2 = router.route(query2)
    print(f"Query: {query2}")
    print(f"Route: {route2} (confidence: {conf2:.2f})")
    print(f"Reason: {reason2}\n")
    
    # Test case 3: Policy guidance query
    query3 = "What are the identity verification requirements for new customers?"
    snippets3 = [
        "Organizations must verify identity through government-issued ID and cross-reference against sanctions lists."
    ]
    route3, conf3, reason3 = router.route(query3, snippets3)
    print(f"Query: {query3}")
    print(f"Route: {route3} (confidence: {conf3:.2f})")
    print(f"Reason: {reason3}\n")
