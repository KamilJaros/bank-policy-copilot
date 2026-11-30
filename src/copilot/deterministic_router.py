"""
Deterministic Routing Engine - Gemini's Production Logic

Implements business rules for routing decisions without LLM interpretation.

Rules implemented:
1. KYC_EXPIRED_RULE: Escalate when KYC is expired or expiring soon
2. HIGH_RISK_TRANSACTION_RULE: Escalate high-value transactions with high-risk indicators
3. NEW_ACCOUNT_RULE: Enhanced scrutiny for new accounts
4. PEP_RULE: Always escalate PEP customers
5. SANCTIONS_RULE: Block sanctioned customers
6. DOCUMENT_EXPIRY_RULE: Require document update when ID is expiring
7. INTERNATIONAL_TRANSFER_RULE: Enhanced checks for international transfers
"""

from typing import Optional, List, Tuple
from datetime import datetime, timedelta

try:
    from .business_params import (
        BusinessParameters,
        PolicyThresholds,
        RoutingContext,
        DeterministicDecision,
        KYCStatus,
        RiskLevel,
    )
except ImportError:
    from business_params import (
        BusinessParameters,
        PolicyThresholds,
        RoutingContext,
        DeterministicDecision,
        KYCStatus,
        RiskLevel,
    )


class DeterministicRoutingEngine:
    """
    Production-ready business logic router from Gemini's approach.
    
    Applies deterministic rules without LLM interpretation.
    If no rule matches, returns None to signal LLM routing needed.
    """
    
    def __init__(self, thresholds: Optional[PolicyThresholds] = None):
        """Initialize with policy thresholds."""
        self.thresholds = thresholds or PolicyThresholds()
    
    def route(self, context: RoutingContext) -> Optional[DeterministicDecision]:
        """
        Apply all business rules in order of priority.
        
        Returns:
            DeterministicDecision if a rule matches, None if LLM routing needed
        """
        params = context.business_params
        
        # Priority 1: Sanctions (absolute block)
        if params.sanctions_match:
            return self._rule_sanctions_block(context)
        
        # Priority 2: PEP (escalate if configured)
        if params.pep_status and self.thresholds.pep_requires_escalation:
            return self._rule_pep_escalate(context)
        
        # Priority 3: KYC Status
        if params.kyc_status == KYCStatus.EXPIRED:
            return self._rule_kyc_expired(context)
        
        if params.kyc_status == KYCStatus.PENDING:
            return self._rule_kyc_pending(context)
        
        # Priority 4: Document Expiry
        if params.document_expiry_days is not None and params.document_expiry_days < 90:
            if params.document_expiry_days <= 0:
                return self._rule_document_expired(context)
            else:
                return self._rule_document_expiring_soon(context)
        
        # Priority 5: New Account Scrutiny
        if params.account_age_days is not None:
            if params.account_age_days < self.thresholds.new_account_scrutiny_days:
                return self._rule_new_account_check(context)
        
        # Priority 6: High-Risk Transaction
        if params.amount_pln is not None:
            if params.amount_pln > self.thresholds.high_risk_threshold_pln:
                if self._is_high_risk(params):
                    return self._rule_high_risk_transaction(context)
        
        # Priority 7: International Transfer Enhanced Checks
        if params.transaction_type:
            is_international = "transfer_international" in str(params.transaction_type).lower()
            if is_international:
                if params.high_risk_jurisdiction or self._is_high_risk_country(params.destination_country):
                    return self._rule_international_transfer_enhanced(context)
        
        # No rule matched - return None for LLM routing
        return None
    
    # ========================================================================
    # Rule Implementations
    # ========================================================================
    
    def _rule_sanctions_block(self, context: RoutingContext) -> DeterministicDecision:
        """Block customer if they match sanctions list."""
        return DeterministicDecision(
            action="BLOCK",
            reason="Customer matches sanctions list. All transactions must be blocked per AML/CFT regulations.",
            applicable_rule="SANCTIONS_RULE",
            affected_policy_sections=["POL-AML-002 § 1.1", "POL-AML-002 § 3.0"],
            next_steps=[
                "Block all account activity immediately",
                "File suspicious activity report (SAR)",
                "Notify compliance department",
                "Do not process any transactions"
            ]
        )
    
    def _rule_pep_escalate(self, context: RoutingContext) -> DeterministicDecision:
        """Escalate PEP customers for manual review."""
        return DeterministicDecision(
            action="ESCALATE",
            reason="Customer flagged as Politically Exposed Person (PEP). Enhanced Due Diligence (EDD) required per AML regulations.",
            applicable_rule="PEP_RULE",
            affected_policy_sections=["POL-AML-003 § 2.1", "POL-AML-003 § 2.3"],
            next_steps=[
                "Conduct Enhanced Due Diligence (EDD)",
                "Verify source of funds",
                "Review all transactions for unusual patterns",
                "Obtain supervisor approval before proceeding"
            ]
        )
    
    def _rule_kyc_expired(self, context: RoutingContext) -> DeterministicDecision:
        """Escalate when KYC is expired."""
        days_overdue = self._days_since_expiry(context.business_params.kyc_expiry_date)
        
        return DeterministicDecision(
            action="ESCALATE",
            reason=f"Customer KYC status is 'expired' ({days_overdue} days overdue). Policy POL-KYC-001 § 2.2 requires immediate escalation and renewal.",
            applicable_rule="KYC_EXPIRED_RULE",
            affected_policy_sections=["POL-KYC-001 § 1.2", "POL-KYC-001 § 2.2"],
            next_steps=[
                "Contact customer immediately to renew KYC documentation",
                f"If not completed within {self.thresholds.kyc_expiry_grace_days} days, suspend account access",
                "Flag for compliance review",
                "Document renewal attempt in customer file"
            ]
        )
    
    def _rule_kyc_pending(self, context: RoutingContext) -> DeterministicDecision:
        """Block transactions when KYC is still pending."""
        return DeterministicDecision(
            action="ESCALATE",
            reason="Customer KYC verification is pending. No transactions can proceed until KYC is completed.",
            applicable_rule="KYC_PENDING_RULE",
            affected_policy_sections=["POL-KYC-001 § 1.1"],
            next_steps=[
                "Complete KYC verification process",
                "Request any missing documentation",
                "Notify customer of KYC status and requirements",
                "Once complete, update KYC status to 'standard' or 'enhanced'"
            ]
        )
    
    def _rule_document_expired(self, context: RoutingContext) -> DeterministicDecision:
        """Block when ID document is expired."""
        return DeterministicDecision(
            action="REQUIRE_DOCUMENT_UPDATE",
            reason="Customer's identity document has expired. Must be renewed before transactions can be processed.",
            applicable_rule="DOCUMENT_EXPIRED_RULE",
            affected_policy_sections=["POL-KYC-001 § 1.3"],
            next_steps=[
                "Request new identity document from customer",
                "Verify document authenticity",
                "Update customer file with new document details",
                "Resume normal transaction processing after verification"
            ]
        )
    
    def _rule_document_expiring_soon(self, context: RoutingContext) -> DeterministicDecision:
        """Warn when ID document is expiring within 90 days."""
        days_until_expiry = context.business_params.document_expiry_days or 0
        
        return DeterministicDecision(
            action="REVIEW_REQUIRED",
            reason=f"Customer's identity document will expire in {days_until_expiry} days. Proactive renewal recommended.",
            applicable_rule="DOCUMENT_EXPIRING_SOON_RULE",
            affected_policy_sections=["POL-KYC-001 § 1.3"],
            next_steps=[
                f"Schedule document renewal 30 days before expiry (in {max(0, days_until_expiry - 30)} days)",
                "Send customer renewal reminder",
                "Update customer contact record if address changed",
                "Prepare for updated KYC information"
            ]
        )
    
    def _rule_new_account_check(self, context: RoutingContext) -> DeterministicDecision:
        """Enhanced scrutiny for new accounts (< 90 days old)."""
        account_age = context.business_params.account_age_days or 0
        
        if context.business_params.amount_pln and context.business_params.amount_pln > self.thresholds.aml_threshold_pln:
            return DeterministicDecision(
                action="REVIEW_REQUIRED",
                reason=f"New account (opened {account_age} days ago) with transaction above AML threshold (PLN {context.business_params.amount_pln:,.0f}). Enhanced scrutiny required.",
                applicable_rule="NEW_ACCOUNT_HIGH_VALUE_RULE",
                affected_policy_sections=["POL-AML-001 § 1.4", "POL-AML-001 § 2.2"],
                next_steps=[
                    "Review transaction for unusual patterns",
                    "Verify source of funds",
                    "Contact customer if necessary to clarify transaction purpose",
                    "Document all due diligence findings"
                ]
            )
        
        return DeterministicDecision(
            action="REVIEW_REQUIRED",
            reason=f"New account (opened {account_age} days ago). Standard enhanced monitoring applies.",
            applicable_rule="NEW_ACCOUNT_RULE",
            affected_policy_sections=["POL-AML-001 § 1.4"],
            next_steps=[
                "Monitor account activity closely during first 90 days",
                "Flag any unusual transaction patterns for review",
                "Maintain detailed transaction logs"
            ]
        )
    
    def _rule_high_risk_transaction(self, context: RoutingContext) -> DeterministicDecision:
        """Escalate high-value transactions with high-risk indicators."""
        amount = context.business_params.amount_pln or 0
        risk_factors = []
        
        if context.business_params.high_risk_jurisdiction:
            risk_factors.append("High-risk jurisdiction involved")
        if context.business_params.transaction_frequency_30d and context.business_params.transaction_frequency_30d > self.thresholds.high_frequency_threshold:
            risk_factors.append("High transaction frequency")
        if context.business_params.kyc_status == KYCStatus.ENHANCED:
            risk_factors.append("Customer flagged for enhanced due diligence")
        
        return DeterministicDecision(
            action="ESCALATE",
            reason=f"High-value transaction (PLN {amount:,.0f}) with risk indicators: {', '.join(risk_factors)}",
            applicable_rule="HIGH_RISK_TRANSACTION_RULE",
            affected_policy_sections=["POL-AML-003 § 1.1", "POL-AML-003 § 2.0"],
            next_steps=[
                "Review transaction purpose and legitimacy",
                "Verify source and destination of funds",
                "Conduct enhanced customer verification",
                "Obtain supervisor approval before execution",
                "File SAR if suspicious patterns detected"
            ]
        )
    
    def _rule_international_transfer_enhanced(self, context: RoutingContext) -> DeterministicDecision:
        """Enhanced checks for international transfers to high-risk countries."""
        dest = context.business_params.destination_country or "unknown"
        
        return DeterministicDecision(
            action="REVIEW_REQUIRED",
            reason=f"International transfer to {dest} (high-risk jurisdiction). Enhanced compliance checks required.",
            applicable_rule="INTERNATIONAL_TRANSFER_RULE",
            affected_policy_sections=["POL-AML-003 § 3.1", "POL-AML-004 § 1.0"],
            next_steps=[
                "Verify recipient details and banking information",
                "Check SWIFT/BIC codes for authenticity",
                "Review sanctions lists for recipient country",
                "Verify source of funds",
                "Document all due diligence findings",
                "Obtain compliance approval before execution"
            ]
        )
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    def _is_high_risk(self, params: BusinessParameters) -> bool:
        """Check if parameters indicate high-risk customer/transaction."""
        if params.pep_status or params.sanctions_match:
            return True
        if params.kyc_status == KYCStatus.ENHANCED:
            return True
        if params.high_risk_jurisdiction:
            return True
        if params.transaction_frequency_30d and params.transaction_frequency_30d > self.thresholds.high_frequency_threshold:
            return True
        return False
    
    def _is_high_risk_country(self, country_code: Optional[str]) -> bool:
        """Check if country is on high-risk list."""
        if not country_code:
            return False
        return country_code.upper() in self.thresholds.high_risk_countries
    
    def _days_since_expiry(self, expiry_date: Optional[str]) -> int:
        """Calculate days since expiry (positive = overdue)."""
        if not expiry_date:
            return 0
        try:
            expiry = datetime.fromisoformat(expiry_date.replace('Z', '+00:00'))
            # Use timezone-aware comparison
            now = datetime.now(expiry.tzinfo) if expiry.tzinfo else datetime.now()
            days_overdue = (now - expiry).days
            return max(0, days_overdue)
        except (ValueError, AttributeError):
            return 0


# ============================================================================
# Example Usage and Testing
# ============================================================================

if __name__ == "__main__":
    from business_params import PolicyThresholds, RoutingContext, BusinessParameters
    
    # Example: Expired KYC
    expired_kyc_context = RoutingContext(
        business_params=BusinessParameters(
            customer_segment="retail",
            kyc_status=KYCStatus.EXPIRED,
            kyc_expiry_date="2023-12-15",
        ),
        applicable_policies=["POL-KYC-001 § 2.2"]
    )
    
    engine = DeterministicRoutingEngine()
    decision = engine.route(expired_kyc_context)
    
    print("Decision:", decision)
    print(f"Action: {decision.action}")
    print(f"Reason: {decision.reason}")
    print(f"Next Steps: {decision.next_steps}")
