"""
Pydantic schema and data models for the Bank Policy Copilot.

Retains legacy auxiliary models and request models. The shared decision
contract is defined in schemas.py and re-exported here.
"""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field
from src.copilot.schemas import PolicyCopilotDecision


# ============================================================================
# Enums
# ============================================================================

RoutePath = Literal[
    "DETERMINISTIC_RULE",
    "PROCESS_CHANGE",
    "POLICY_GUIDANCE",
    "HITL_ESCALATION"
]

SeverityLevel = Literal["info", "warning", "critical"]


# ============================================================================
# Citation Model
# ============================================================================

class Citation(BaseModel):
    """
    Source reference to a specific location in a policy document.
    
    Every claim in the answer should be traceable back to a citation.
    """
    doc_id: str = Field(
        ...,
        description="Document identifier (e.g., 'KYC_POLICY_v2.1')"
    )
    section: str = Field(
        ...,
        description="Section/paragraph identifier (e.g., '3.2.1')"
    )
    section_title: str = Field(
        ...,
        description="Human-readable section title"
    )
    version: str = Field(
        ...,
        description="Document version (e.g., '2.1')"
    )
    effective_date: str = Field(
        ...,
        description="Effective date of this document version (ISO 8601 format)"
    )
    text: str = Field(
        ...,
        description="Exact text snippet from the document"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "doc_id": "KYC_POLICY_v2.1",
                "section": "3.2.1",
                "section_title": "Identity Verification - Standard Process",
                "version": "2.1",
                "effective_date": "2024-01-15",
                "text": "Organizations must verify identity through government-issued ID or..."
            }
        }


# ============================================================================
# Policy Gap Model
# ============================================================================

class PolicyGap(BaseModel):
    """
    Represents an explicit gap or ambiguity in policy coverage.
    
    Used when a question cannot be definitively answered from existing
    documentation and manual review is needed.
    """
    area: str = Field(
        ...,
        description="Policy area or topic with missing coverage"
    )
    description: str = Field(
        ...,
        description="Description of what is missing or ambiguous"
    )
    severity: SeverityLevel = Field(
        ...,
        description="Impact severity: 'info', 'warning', or 'critical'"
    )
    suggested_action: Optional[str] = Field(
        default=None,
        description="Recommended action to address this gap"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "area": "Exception Handling for High-Risk Jurisdictions",
                "description": "Policy does not explicitly define 'high-risk' jurisdiction list or threshold",
                "severity": "critical",
                "suggested_action": "Establish and maintain a formal list of high-risk jurisdictions with annual review"
            }
        }


# ============================================================================
# Process Improvement Recommendation
# ============================================================================

class ProcessImprovement(BaseModel):
    """
    Recommendation for a process change or deterministic rule implementation.
    
    Suggested when the query root cause is a process defect or missing
    automation rule, rather than a need for LLM interpretation.
    """
    title: str = Field(
        ...,
        description="Short title of the improvement"
    )
    description: str = Field(
        ...,
        description="Detailed description of the issue and recommendation"
    )
    affected_stakeholders: List[str] = Field(
        default=[],
        description="Teams or roles affected by this change"
    )
    estimated_effort: Optional[Literal["low", "medium", "high"]] = Field(
        default=None,
        description="Estimated implementation effort, if assessed"
    )
    business_benefit: str = Field(
        ...,
        description="Expected business benefit (e.g., risk reduction, efficiency gain)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "title": "Add Email Field to Onboarding Form",
                "description": "Current form lacks email field. Analysts manually re-enter from emails, creating duplication and errors.",
                "affected_stakeholders": ["Operations", "Compliance", "IT"],
                "estimated_effort": "low",
                "business_benefit": "Reduce manual re-keying errors by ~40%; improve customer contact accuracy"
            }
        }


# ============================================================================
# Main Output Contract
# ============================================================================

# ============================================================================
# Request Models
# ============================================================================

class PolicyCopilotRequest(BaseModel):
    """
    Request to the Bank Policy Copilot system.
    """
    query: str = Field(
        ...,
        description="User's query or request"
    )
    
    context: Optional[str] = Field(
        default=None,
        description="Optional additional context (e.g., customer segment, risk level)"
    )
    
    document_filter: Optional[List[str]] = Field(
        default=None,
        description="Optional list of doc_ids to search within (e.g., ['KYC_POLICY_v2.1'])"
    )
    
    require_escalation_gate: bool = Field(
        default=True,
        description="Whether to enforce HITL escalation on ambiguity"
    )
    
    model_preference: Optional[str] = Field(
        default=None,
        description="Optional model selection hint (e.g., 'fast' or 'accurate')"
    )


# ============================================================================
# Batch Processing
# ============================================================================

class BatchRequest(BaseModel):
    """
    Request to process a batch of queries.
    """
    queries: List[PolicyCopilotRequest] = Field(
        ...,
        description="List of queries to process"
    )
    
    batch_id: Optional[str] = Field(
        default=None,
        description="Optional batch identifier for tracking"
    )


class BatchResponse(BaseModel):
    """
    Response containing batch processing results.
    """
    batch_id: str
    
    decisions: List[PolicyCopilotDecision] = Field(
        ...,
        description="Decisions for each query"
    )
    
    summary: dict = Field(
        default_factory=dict,
        description="Batch-level statistics (e.g., routing distribution, avg confidence)"
    )
