"""Structured routing against the current sample policy corpus."""

from typing import Optional

try:
    from .business_params import (
        CustomerSegment, DeterministicDecision, KYCStatus, PolicyThresholds, RoutingContext,
    )
except ImportError:
    from business_params import (
        CustomerSegment, DeterministicDecision, KYCStatus, PolicyThresholds, RoutingContext,
    )


class DeterministicRoutingEngine:
    """Apply supported rules only when their required facts are supplied."""

    def __init__(self, thresholds: Optional[PolicyThresholds] = None):
        if thresholds is not None and thresholds != PolicyThresholds():
            raise ValueError("Legacy threshold overrides are not supported by the current policy corpus")
        self.thresholds = thresholds or PolicyThresholds()

    def route(self, context: RoutingContext) -> Optional[DeterministicDecision]:
        if context.policy_thresholds != PolicyThresholds():
            raise ValueError("Legacy threshold overrides are not supported by the current policy corpus")
        p = context.business_params
        block_outgoing = (
            p.kyc_status in (KYCStatus.EXPIRED, KYCStatus.POLICY_EXPIRED)
            and p.request_type == "outgoing_transaction"
            and p.amount_pln is not None
            and p.amount_pln > 5000
        )
        risk_reasons = []
        risk_sections = []
        sanctions_risk = p.sanctions_match or p.customer_segment == CustomerSegment.SANCTIONED
        pep_risk = p.pep_status or p.customer_segment == CustomerSegment.POLITICAL_EXPOSED
        if sanctions_risk or p.high_risk_jurisdiction:
            risk_reasons.append("A potential sanctions or jurisdiction risk requires human review; the current corpus does not specify the applicable rule.")
        if pep_risk:
            risk_reasons.append("PEP cases require approval by a senior AML analyst.")
            risk_sections.append("POL-KYC-001 § 3.2")
        if p.phishing_suspected:
            if p.request_type == "transfer_complaint" and p.strong_customer_authentication is True:
                risk_reasons.append("The complaint requires immediate referral to the Fraud team and HITL.")
                risk_sections.append("POL-CMP-003 § 2.2")
            else:
                risk_reasons.append("Suspected phishing requires human review; verify the transaction and authentication details.")
        if risk_reasons:
            if block_outgoing:
                risk_reasons.append("Suspend the outgoing transaction above 5,000 PLN until identity is confirmed.")
                risk_sections.append("POL-KYC-001 § 3.1")
            return DeterministicDecision(
                action="ESCALATE",
                reason=" ".join(risk_reasons),
                applicable_rule=(
                    "UNSUPPORTED_RISK_REVIEW" if sanctions_risk or p.high_risk_jurisdiction
                    else "PEP_RULE" if pep_risk else "PHISHING_REVIEW"
                ),
                affected_policy_sections=risk_sections,
            )
        if block_outgoing:
            return DeterministicDecision(
                action="BLOCK",
                reason="Suspend the outgoing transaction above 5,000 PLN until identity is confirmed.",
                applicable_rule="KYC_EXPIRED_OUTGOING",
                affected_policy_sections=["POL-KYC-001 § 3.1"],
            )
        if p.request_type == "limit_change" and p.missing_authorization_phone:
            return DeterministicDecision(
                action="PROCESS_CHANGE",
                reason="Update the customer's authorization channel before reconsidering the limit application.",
                applicable_rule="MISSING_AUTHORIZATION_PHONE",
                affected_policy_sections=["POL-LIM-002 § 3.1"],
            )
        if p.kyc_pesel_discrepancy_due_to_missing_field:
            return DeterministicDecision(
                action="PROCESS_CHANGE",
                reason="Review the KYC form discrepancy and correct the source CRM data.",
                applicable_rule="KYC_FORM_CORRECTION",
                affected_policy_sections=["POL-KYC-001 § 2.2"],
            )
        if (
            p.request_type == "card_complaint"
            and p.amount_pln is not None
            and p.amount_pln <= 150
            and p.prior_claims_180d == 0
            and p.pep_status is False
        ):
            return DeterministicDecision(
                action="CONDITIONAL_APPROVAL",
                reason="The individual card complaint qualifies for automatic conditional approval.",
                applicable_rule="COMPLAINT_FAST_TRACK",
                affected_policy_sections=["POL-CMP-003 § 2.1"],
            )
        if p.request_type == "limit_change" and p.requested_limit_pln is not None:
            requested = p.requested_limit_pln
            if (
                (p.customer_segment == CustomerSegment.RETAIL and requested > 20000)
                or (p.current_daily_limit_pln is not None and requested > 2 * p.current_daily_limit_pln)
            ):
                return DeterministicDecision(
                    action="ESCALATE",
                    reason="The request requires verification of incoming funds over the last three months.",
                    applicable_rule="LIMIT_INCOME_REVIEW",
                    affected_policy_sections=["POL-LIM-002 § 2.1"],
                )
            limits = {
                CustomerSegment.RETAIL: 20000,
                CustomerSegment.AFFLUENT: 50000,
                CustomerSegment.SME: 100000,
            }
            standard_limit = limits.get(p.customer_segment)
            if (
                standard_limit is not None
                and requested <= standard_limit
                and p.current_daily_limit_pln is not None
                and p.kyc_status == KYCStatus.VERIFIED
                and p.account_over_six_months is True
                and p.pep_status is False
            ):
                return DeterministicDecision(
                    action="APPROVE",
                    reason="The limit change meets the conditions for automatic processing.",
                    applicable_rule="STANDARD_LIMIT_CHANGE",
                    affected_policy_sections=["POL-LIM-002 § 1.1", "POL-LIM-002 § 1.2"],
                )
        return None
