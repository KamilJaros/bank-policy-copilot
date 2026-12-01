"""
Business parameters and rule engine for deterministic routing.

Integrates Gemini's production-ready business logic with our generic routing.
Handles:
- Customer segment classification (retail, SME, corporate)
- KYC status evaluation
- Transaction amount thresholds
- Geographic risk assessment
- Policy parameter extraction
"""

from typing import Dict, List, Optional, Literal, Any
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# Enums for Business Classifications
# ============================================================================

class CustomerSegment(str, Enum):
    """Customer classification for routing decisions."""
    RETAIL = "retail"
    AFFLUENT = "affluent"
    SME = "sme"
    CORPORATE = "corporate"
    HIGH_NET_WORTH = "high_net_worth"
    POLITICAL_EXPOSED = "political_exposed"
    SANCTIONED = "sanctioned"


class KYCStatus(str, Enum):
    """KYC verification status."""
    PENDING = "pending"
    STANDARD = "standard"
    ENHANCED = "enhanced"
    EXPIRED = "expired"
    VERIFIED = "KYC_VERIFIED"
    POLICY_EXPIRED = "KYC_EXPIRED"
    FAILED = "failed"
    EXEMPTED = "exempted"


class RiskLevel(str, Enum):
    """Risk assessment level."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TransactionType(str, Enum):
    """Transaction classification."""
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER_DOMESTIC = "transfer_domestic"
    TRANSFER_INTERNATIONAL = "transfer_international"
    LOAN_APPLICATION = "loan_application"
    ACCOUNT_OPENING = "account_opening"
    DOCUMENT_UPDATE = "document_update"


# ============================================================================
# Business Parameters Model
# ============================================================================

class BusinessParameters(BaseModel):
    """
    Business context and customer data for routing decisions.
    
    Extracted from customer queries and used by the deterministic routing engine.
    Maps to Gemini's production-logic parameters.
    """
    
    # Customer Context
    customer_segment: Optional[CustomerSegment] = Field(
        default=None,
        description="Customer classification: retail, SME, corporate, etc."
    )
    
    kyc_status: Optional[KYCStatus] = Field(
        default=None,
        description="Current KYC verification status"
    )
    
    kyc_expiry_date: Optional[str] = Field(
        default=None,
        description="KYC document expiration date (ISO 8601)"
    )
    
    # Transaction Context
    transaction_type: Optional[TransactionType] = Field(
        default=None,
        description="Type of transaction or request"
    )
    
    amount_pln: Optional[float] = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
        description="Transaction amount in Polish Zloty"
    )

    request_type: Optional[Literal[
        "outgoing_transaction", "card_complaint", "transfer_complaint", "limit_change"
    ]] = None
    prior_claims_180d: Optional[int] = Field(default=None, ge=0, strict=True)
    requested_limit_pln: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    current_daily_limit_pln: Optional[float] = Field(default=None, ge=0, allow_inf_nan=False)
    account_over_six_months: Optional[bool] = None
    missing_authorization_phone: bool = False
    kyc_pesel_discrepancy_due_to_missing_field: bool = False
    phishing_suspected: bool = False
    strong_customer_authentication: Optional[bool] = None
    
    # Geographic Risk
    source_country: Optional[str] = Field(
        default=None,
        description="Customer country of residence (ISO 2 code)"
    )
    
    destination_country: Optional[str] = Field(
        default=None,
        description="Recipient country (for transfers)"
    )
    
    high_risk_jurisdiction: Optional[bool] = Field(
        default=False,
        description="Whether transaction involves high-risk jurisdiction"
    )
    
    # Risk Indicators
    pep_status: Optional[bool] = Field(
        default=None,
        description="Politically Exposed Person flag"
    )
    
    sanctions_match: Optional[bool] = Field(
        default=False,
        description="Whether customer matches sanctions lists"
    )
    
    # Document Status
    document_valid: Optional[bool] = Field(
        default=None,
        description="Whether customer's identity document is valid"
    )
    
    document_expiry_days: Optional[int] = Field(
        default=None,
        description="Days until customer's identity document expires"
    )
    
    # Business Rules Context
    account_age_days: Optional[int] = Field(
        default=None,
        description="Days since account opening"
    )
    
    transaction_frequency_30d: Optional[int] = Field(
        default=None,
        description="Number of transactions in last 30 days"
    )
    
    # Policy Decision Context
    matching_policy_section: Optional[str] = Field(
        default=None,
        description="Policy section reference that applies (e.g., 'POL-KYC-001 § 2.2')"
    )

    @field_validator("customer_segment", mode="before")
    @classmethod
    def normalize_customer_segment(cls, value):
        return value.lower() if isinstance(value, str) else value
    
    class Config:
        json_schema_extra = {
            "example": {
                "customer_segment": "retail",
                "kyc_status": "expired",
                "kyc_expiry_date": "2023-12-15",
                "transaction_type": "transfer_international",
                "amount_pln": 50000.0,
                "source_country": "PL",
                "destination_country": "UA",
                "high_risk_jurisdiction": True,
                "pep_status": False,
                "sanctions_match": False,
                "document_valid": False,
                "document_expiry_days": -45,
                "account_age_days": 730,
                "transaction_frequency_30d": 12,
                "matching_policy_section": "POL-KYC-001 § 2.2"
            }
        }


# ============================================================================
# Policy Rules and Thresholds
# ============================================================================

class PolicyThresholds(BaseModel):
    """
    Legacy configuration retained for compatibility.

    The current corpus does not support custom threshold overrides.
    """
    
    # KYC Thresholds
    kyc_refresh_days: int = Field(
        default=730,
        description="Days between KYC renewals (default: 2 years)"
    )
    
    kyc_expiry_grace_days: int = Field(
        default=14,
        description="Grace period after KYC expiry before account suspension (default: 14 days)"
    )
    
    document_validity_days: int = Field(
        default=365,
        description="Minimum document validity duration required (default: 1 year)"
    )
    
    # Transaction Thresholds
    aml_threshold_pln: float = Field(
        default=10000.0,
        description="Amount above which AML checks are mandatory (default: 10,000 PLN)"
    )
    
    high_risk_threshold_pln: float = Field(
        default=100000.0,
        description="Amount for high-risk transaction flagging (default: 100,000 PLN)"
    )
    
    # Escalation Rules
    new_account_scrutiny_days: int = Field(
        default=90,
        description="Days for new accounts to receive enhanced scrutiny (default: 90 days)"
    )
    
    high_frequency_threshold: int = Field(
        default=20,
        description="Transaction count in 30 days for high-frequency flag (default: 20)"
    )
    
    # Geographic Risk
    high_risk_countries: List[str] = Field(
        default=["KP", "IR", "SY", "CU"],
        description="List of high-risk country codes (ISO 2)"
    )
    
    # PEP Handling
    pep_requires_escalation: bool = Field(
        default=True,
        description="Whether PEP status always requires escalation"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "kyc_refresh_days": 730,
                "kyc_expiry_grace_days": 14,
                "document_validity_days": 365,
                "aml_threshold_pln": 10000.0,
                "high_risk_threshold_pln": 100000.0,
                "new_account_scrutiny_days": 90,
                "high_frequency_threshold": 20,
                "high_risk_countries": ["KP", "IR", "SY", "CU", "UA"],
                "pep_requires_escalation": True
            }
        }


# ============================================================================
# Routing Decision Context
# ============================================================================

class RoutingContext(BaseModel):
    """
    Complete context for a routing decision.
    
    Combines:
    - Business parameters (customer data)
    - Policy thresholds (rules)
    - Policy sections (applicable guidance)
    
    Used by both deterministic and LLM-based routers.
    """
    
    business_params: BusinessParameters = Field(
        ...,
        description="Customer and transaction context"
    )
    
    policy_thresholds: PolicyThresholds = Field(
        default_factory=PolicyThresholds,
        description="Business rules and thresholds"
    )
    
    applicable_policies: List[str] = Field(
        default=[],
        description="Policy section references that apply (e.g., ['POL-KYC-001 § 1.2', 'POL-AML-003 § 2.1'])"
    )
    
    # Computed fields
    risk_level: Optional[RiskLevel] = Field(
        default=None,
        description="Computed overall risk level based on parameters"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "business_params": {
                    "customer_segment": "retail",
                    "kyc_status": "expired",
                    "amount_pln": 50000.0,
                    "high_risk_jurisdiction": True
                },
                "policy_thresholds": {
                    "kyc_refresh_days": 730,
                    "aml_threshold_pln": 10000.0
                },
                "applicable_policies": ["POL-KYC-001 § 2.2", "POL-AML-003 § 1.1"],
                "risk_level": "high"
            }
        }


# ============================================================================
# Decision Result (Deterministic Router Output)
# ============================================================================

class DeterministicDecision(BaseModel):
    """
    Result from deterministic business logic routing.
    
    When this is not None, it means the routing decision can be made
    without LLM interpretation based solely on business rules.
    """
    
    action: Literal[
        "APPROVE",
        "CONDITIONAL_APPROVAL",
        "PROCESS_CHANGE",
        "ESCALATE",
        "REQUIRE_DOCUMENT_UPDATE",
        "BLOCK",
        "REVIEW_REQUIRED"
    ] = Field(
        ...,
        description="Deterministic action"
    )
    
    reason: str = Field(
        ...,
        description="Explanation of the decision"
    )
    
    applicable_rule: str = Field(
        ...,
        description="Which policy rule triggered this decision (e.g., 'KYC_EXPIRED_RULE')"
    )
    
    affected_policy_sections: List[str] = Field(
        default=[],
        description="Policy sections that mandate this decision"
    )
    
    next_steps: Optional[List[str]] = Field(
        default=None,
        description="Recommended next steps for the customer or staff"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "action": "ESCALATE",
                "reason": "Customer KYC status is 'expired' (45 days overdue). Policy POL-KYC-001 § 2.2 requires escalation for expired KYC.",
                "applicable_rule": "KYC_EXPIRED_RULE",
                "affected_policy_sections": ["POL-KYC-001 § 1.2", "POL-KYC-001 § 2.2"],
                "next_steps": [
                    "Contact customer to renew KYC documentation",
                    "If not completed within 14 days, suspend account access",
                    "Flag for compliance review"
                ]
            }
        }
