"""
Triage module: Query routing and decision logic.

Routes queries to appropriate handling paths:
- DETERMINISTIC_RULE
- PROCESS_CHANGE
- POLICY_GUIDANCE
- HITL_ESCALATION
"""

from .router import TriageRouter

__all__ = ["TriageRouter"]
