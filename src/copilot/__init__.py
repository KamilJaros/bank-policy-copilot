"""
Copilot module: Core decision-making and output validation.

Handles:
- Citation grounding
- Policy gap flagging
- Output validation
- Safe fallback handling
"""

from .engine import run_policy_copilot
from .schemas import PolicyCitation, PolicyCopilotDecision, RouteType

__all__ = ["PolicyCitation", "PolicyCopilotDecision", "RouteType", "run_policy_copilot"]
