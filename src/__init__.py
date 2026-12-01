"""
Bank Policy Copilot: Main package initialization.

Exports key classes and functions from submodules.
"""

__version__ = "0.1.0"
__author__ = "AI Solution Design Team"

from src.copilot.schema import (
    PolicyCopilotDecision,
    Citation,
    PolicyGap,
    ProcessImprovement,
    PolicyCopilotRequest,
    BatchRequest,
    BatchResponse,
)
from src.copilot import PolicyCitation, RouteType, run_policy_copilot

from src.triage.router import TriageRouter

__all__ = [
    "PolicyCopilotDecision",
    "PolicyCitation",
    "RouteType",
    "run_policy_copilot",
    "Citation",
    "PolicyGap",
    "ProcessImprovement",
    "PolicyCopilotRequest",
    "BatchRequest",
    "BatchResponse",
    "TriageRouter",
]
