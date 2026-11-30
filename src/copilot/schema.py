"""
Pydantic schema and data models for the Bank Policy Copilot.

Defines:
- Citation: Source reference to a policy document
- PolicyCopilotDecision: Main output contract for all assistant decisions
- Enums for routing paths and severity levels
"""

from typing import List, Literal, Optional
from datetime import datetime
from pydantic import BaseModel, Field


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
    estimated_effort: Literal["low", "medium", "high"] = Field(
        ...,
        description="Estimated implementation effort"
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

class PolicyCopilotDecision(BaseModel):
    """
    Structured output contract for all Bank Policy Copilot decisions.
    
    Every response from the system conforms to this schema, ensuring
    consistency across different routing paths and enabling downstream
    automation and audit.
    """
    
    # Route classification (required)
    route: RoutePath = Field(
        ...,
        description="Routing path: DETERMINISTIC_RULE, PROCESS_CHANGE, POLICY_GUIDANCE, or HITL_ESCALATION"
    )
    
    # Main response (required)
    answer: str = Field(
        ...,
        description="Main response text; content depends on route"
    )
    
    # Citations (required when applicable)
    citations: List[Citation] = Field(
        default=[],
        description="Source citations from policy documents; required for POLICY_GUIDANCE route"
    )
    
    # Policy gaps (required when applicable)
    policy_gaps: List[PolicyGap] = Field(
        default=[],
        description="Explicit gaps, ambiguities, or missing coverage flagged by the system"
    )
    
    # Process improvement (optional)
    process_improvement: Optional[ProcessImprovement] = Field(
        default=None,
        description="Recommended process change or deterministic rule; populated for PROCESS_CHANGE and DETERMINISTIC_RULE routes"
    )
    
    # Metadata
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence score for this decision (0.0 to 1.0)"
    )
    
    reasoning: str = Field(
        default="",
        description="Internal reasoning for the routing decision"
    )
    
    escalation_required: bool = Field(
        default=False,
        description="Whether manual review/escalation is required"
    )
    
    escalation_reason: Optional[str] = Field(
        default=None,
        description="Reason for escalation if applicable"
    )
    
    generated_at: Optional[str] = Field(
        default=None,
        description="ISO 8601 timestamp when this decision was generated"
    )
    
    # NEW: Hybrid approach fields (from Gemini's approach)
    matched_policy_hint: Optional[str] = Field(
        default=None,
        description="Policy section reference (e.g., 'POL-KYC-001 § 2.2')"
    )
    
    rationale_detailed: Optional[str] = Field(
        default=None,
        description="Detailed business logic explanation for the routing decision"
    )
    
    business_params_applied: Optional[dict] = Field(
        default=None,
        description="Business parameters used in the routing decision (e.g., amount_pln, kyc_status)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "route": "POLICY_GUIDANCE",
                "answer": "According to the KYC Policy v2.1, organizations must verify identity through government-issued ID and cross-reference against sanctions lists within 48 hours of initial contact.",
                "citations": [
                    {
                        "doc_id": "KYC_POLICY_v2.1",
                        "section": "3.2.1",
                        "section_title": "Identity Verification - Standard Process",
                        "version": "2.1",
                        "effective_date": "2024-01-15",
                        "text": "Organizations must verify identity through government-issued ID and cross-reference against sanctions lists within 48 hours of initial contact."
                    }
                ],
                "policy_gaps": [],
                "process_improvement": None,
                "confidence": 0.95,
                "reasoning": "Query directly addressed in policy section 3.2.1 with clear procedure.",
                "escalation_required": False,
                "generated_at": "2024-11-30T14:32:00Z"
            }
        }

    def model_post_init(self, __context):
        """
        Post-initialization validation logic.
        
        Ensures consistency between route and other fields:
        - POLICY_GUIDANCE: citations required
        - PROCESS_CHANGE / DETERMINISTIC_RULE: process_improvement expected
        - HITL_ESCALATION: policy_gaps and escalation_required should be True
        """
        if self.route == "POLICY_GUIDANCE":
            if not self.citations:
                raise ValueError(
                    "POLICY_GUIDANCE route requires at least one citation"
                )
        
        if self.route in ["PROCESS_CHANGE", "DETERMINISTIC_RULE"]:
            if not self.process_improvement:
                raise ValueError(
                    f"{self.route} route should include a process_improvement recommendation"
                )
        
        if self.route == "HITL_ESCALATION":
            if not self.escalation_required:
                self.escalation_required = True
            if not self.escalation_reason:
                raise ValueError(
                    "HITL_ESCALATION route requires an escalation_reason"
                )
    
    def has_critical_gaps(self) -> bool:
        """Check if any policy gaps are marked as critical."""
        return any(gap.severity == "critical" for gap in self.policy_gaps)
    
    def __str__(self) -> str:
        """Human-readable representation."""
        return f"PolicyCopilotDecision(route={self.route}, confidence={self.confidence:.2f}, escalation={self.escalation_required})"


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
