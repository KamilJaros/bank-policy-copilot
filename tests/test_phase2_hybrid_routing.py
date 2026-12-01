"""Regression tests for routing and legacy inputs against the current corpus."""

import pytest
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "copilot"))

from business_params import (
    BusinessParameters,
    PolicyThresholds,
    RoutingContext,
    DeterministicDecision,
    CustomerSegment,
    KYCStatus,
    RiskLevel,
    TransactionType,
)
from deterministic_router import DeterministicRoutingEngine
from orchestrator import HybridRoutingOrchestrator


# ============================================================================
# Test Data Fixtures
# ============================================================================

@pytest.fixture
def default_thresholds():
    """Default policy thresholds."""
    return PolicyThresholds()


@pytest.fixture
def routing_engine(default_thresholds):
    """Deterministic routing engine."""
    return DeterministicRoutingEngine(default_thresholds)


@pytest.fixture
def orchestrator(default_thresholds):
    """Hybrid routing orchestrator."""
    return HybridRoutingOrchestrator(default_thresholds, verbose=False)


# ============================================================================
# Test: KYC_EXPIRED_RULE
# ============================================================================

class TestKYCExpiredRule:
    """Test KYC expiration rule."""
    
    def test_kyc_expired_without_transaction_context_has_no_rule(self, routing_engine):
        """Expired status alone does not establish an outgoing transaction."""
        expired_date = (datetime.now() - timedelta(days=45)).isoformat()
        
        context = RoutingContext(
            business_params=BusinessParameters(
                kyc_status=KYCStatus.EXPIRED,
                kyc_expiry_date=expired_date,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None
    
    def test_kyc_pending_does_not_invent_policy_rule(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                kyc_status=KYCStatus.PENDING,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None
    
    def test_kyc_standard_no_escalation(self, routing_engine):
        """KYC standard status should not trigger rule."""
        context = RoutingContext(
            business_params=BusinessParameters(
                kyc_status=KYCStatus.STANDARD,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None  # No deterministic rule matches


# ============================================================================
# Test: SANCTIONS_RULE
# ============================================================================

class TestSanctionsRule:
    """Test sanctions matching rule."""
    
    def test_sanctions_match_requires_review(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                sanctions_match=True,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is not None
        assert decision.action == "ESCALATE"
        assert decision.applicable_rule == "UNSUPPORTED_RISK_REVIEW"
        assert decision.affected_policy_sections == []


# ============================================================================
# Test: PEP_RULE
# ============================================================================

class TestPEPRule:
    """Test Politically Exposed Person rule."""
    
    def test_pep_requires_escalation(self, routing_engine):
        """PEP status should trigger ESCALATE."""
        context = RoutingContext(
            business_params=BusinessParameters(
                pep_status=True,
            ),
            policy_thresholds=PolicyThresholds(pep_requires_escalation=True)
        )
        
        decision = routing_engine.route(context)
        assert decision is not None
        assert decision.action == "ESCALATE"
        assert decision.applicable_rule == "PEP_RULE"
        assert decision.affected_policy_sections == ["POL-KYC-001 § 3.2"]
    
    def test_pep_escalation_cannot_be_disabled(self, routing_engine):
        thresholds = PolicyThresholds(pep_requires_escalation=False)
        with pytest.raises(ValueError, match="threshold overrides"):
            DeterministicRoutingEngine(thresholds)


# ============================================================================
# Test: DOCUMENT_EXPIRY_RULE
# ============================================================================

class TestDocumentExpiryRule:
    """Test identity document expiration rules."""
    
    def test_document_expired_has_no_unsupported_automatic_rule(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                document_expiry_days=-5,  # 5 days overdue
                document_valid=False,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None
    
    def test_document_expiring_soon_has_no_unsupported_rule(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                document_expiry_days=30,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None
    
    def test_document_valid_no_rule(self, routing_engine):
        """Valid document should not trigger rule."""
        context = RoutingContext(
            business_params=BusinessParameters(
                document_expiry_days=200,  # > 90 days
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None  # No rule matches


# ============================================================================
# Test: NEW_ACCOUNT_RULE
# ============================================================================

class TestNewAccountRule:
    """Test new account enhanced scrutiny rule."""
    
    def test_new_account_has_no_unsupported_aml_rule(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                account_age_days=30,  # < 90 days
                amount_pln=50000.0,  # > 10k AML threshold
            ),
            policy_thresholds=PolicyThresholds(
                new_account_scrutiny_days=90,
                aml_threshold_pln=10000.0
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None
    
    def test_mature_account_no_rule(self, routing_engine):
        """Account > 90 days old should not trigger rule."""
        context = RoutingContext(
            business_params=BusinessParameters(
                account_age_days=180,  # > 90 days
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None  # No rule matches


# ============================================================================
# Test: HIGH_RISK_TRANSACTION_RULE
# ============================================================================

class TestHighRiskTransactionRule:
    """Test high-value transaction with risk indicators."""
    
    def test_high_value_high_risk_jurisdiction(self, routing_engine):
        """High-value transaction to high-risk jurisdiction escalates."""
        context = RoutingContext(
            business_params=BusinessParameters(
                amount_pln=150000.0,  # > 100k high-risk threshold
                high_risk_jurisdiction=True,
            ),
            policy_thresholds=PolicyThresholds(
                high_risk_threshold_pln=100000.0
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is not None
        assert decision.action == "ESCALATE"
        assert decision.applicable_rule == "UNSUPPORTED_RISK_REVIEW"
        assert decision.affected_policy_sections == []
    
    def test_low_value_high_risk_still_escalates(self, routing_engine):
        context = RoutingContext(
            business_params=BusinessParameters(
                amount_pln=5000.0,  # < 100k high-risk threshold
                high_risk_jurisdiction=True,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision.action == "ESCALATE"
        assert decision.affected_policy_sections == []


# ============================================================================
# Test: INTERNATIONAL_TRANSFER_RULE
# ============================================================================

class TestInternationalTransferRule:
    """Test international transfer to high-risk countries."""
    
    def test_international_transfer_high_risk_country(self, routing_engine):
        """Transfer to high-risk country requires review."""
        engine = DeterministicRoutingEngine()
        
        context = RoutingContext(
            business_params=BusinessParameters(
                transaction_type=TransactionType.TRANSFER_INTERNATIONAL,
                destination_country="KP",  # North Korea - high risk
                high_risk_jurisdiction=True,
            ),
        )
        
        decision = engine.route(context)
        assert decision is not None, "Should match international transfer rule"
        assert decision.action == "ESCALATE"
        assert decision.applicable_rule == "UNSUPPORTED_RISK_REVIEW"
    
    def test_domestic_transfer_no_rule(self, routing_engine):
        """Domestic transfer should not trigger rule."""
        context = RoutingContext(
            business_params=BusinessParameters(
                transaction_type=TransactionType.TRANSFER_DOMESTIC,
            )
        )
        
        decision = routing_engine.route(context)
        assert decision is None  # Not international


# ============================================================================
# Test: Rule Priority
# ============================================================================

class TestRulePriority:
    """Test that rules are applied in correct priority order."""
    
    def test_sanctions_before_pep(self, routing_engine):
        """Sanctions should be checked before PEP."""
        context = RoutingContext(
            business_params=BusinessParameters(
                sanctions_match=True,  # Priority 1
                pep_status=True,       # Priority 2
            )
        )
        
        decision = routing_engine.route(context)
        assert decision.applicable_rule == "UNSUPPORTED_RISK_REVIEW"
        assert decision.action == "ESCALATE"
    
    def test_pep_before_kyc(self, routing_engine):
        """PEP should be checked before KYC."""
        context = RoutingContext(
            business_params=BusinessParameters(
                pep_status=True,                    # Priority 2
                kyc_status=KYCStatus.EXPIRED,       # Priority 3
            )
        )
        
        decision = routing_engine.route(context)
        assert decision.applicable_rule == "PEP_RULE"  # Not KYC


# ============================================================================
# Test: Orchestrator Integration
# ============================================================================

class TestHybridOrchestrator:
    """Test orchestrator combining deterministic and LLM-based routing."""
    
    def test_deterministic_decision_converts_to_policy_decision(self, orchestrator):
        """Deterministic decision should convert to PolicyCopilotDecision."""
        from business_params import BusinessParameters as BP
        
        decision = orchestrator.route_with_business_context(
            query="Expired KYC",
            business_params=BP(
                kyc_status=KYCStatus.EXPIRED,
                request_type="outgoing_transaction",
                amount_pln=5001,
                kyc_expiry_date=(datetime.now() - timedelta(days=30)).isoformat()
            )
        )
        
        assert decision.route == "DETERMINISTIC_RULE"
        assert decision.requires_hitl is False
        assert "POL-KYC-001 § 3.1" in decision.answer
    
    def test_no_match_fallback_to_llm_routing(self, orchestrator):
        """No deterministic match should fallback to LLM routing."""
        decision = orchestrator.route_with_business_context(
            query="How do we handle customer privacy?",
            business_params=BusinessParameters(),
            retrieved_snippets=[]
        )
        
        assert decision.route == "HITL_ESCALATION"
        assert decision.requires_hitl


# ============================================================================
# Test: Schema Validation
# ============================================================================

class TestSchemaValidation:
    """Test schema validation and constraints."""
    
    def test_business_parameters_validation(self):
        """BusinessParameters should validate constraints."""
        # Valid
        params = BusinessParameters(
            amount_pln=1000.0,
            account_age_days=30
        )
        assert params.amount_pln == 1000.0
        
        # Invalid: negative amount should raise
        with pytest.raises(ValueError):
            BusinessParameters(amount_pln=-100.0)
    
    def test_routing_context_complete(self):
        """RoutingContext should contain all required fields."""
        context = RoutingContext(
            business_params=BusinessParameters(kyc_status=KYCStatus.STANDARD),
            policy_thresholds=PolicyThresholds(),
            applicable_policies=["POL-KYC-001"]
        )
        
        assert context.business_params is not None
        assert context.policy_thresholds is not None
        assert len(context.applicable_policies) > 0


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    # Run all tests with verbose output
    pytest.main([__file__, "-v", "--tb=short"])
