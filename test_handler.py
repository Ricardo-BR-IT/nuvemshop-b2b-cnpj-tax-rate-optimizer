import pytest
import json
import hmac
import hashlib
from handler import execute_action, handle_webhook

@pytest.fixture
def base_payload():
    return {
        "customer_cnpj": "12345678000199",
        "customer_state": "SP",
        "product_ncm": "8517.12.31",
        "base_price": 1500.0,
        "apply_ipi": True,
        "wholesale_tier_id": "tier_gold_5",
        "is_tax_exempt": False
    }

def test_validate_cnpj_action(base_payload):
    """Test CNPJ validation logic via execute_action."""
    # 11.222.333/0001-81 is a valid format, but let's test the provided payload
    # 12345678000199 is mathematically invalid, should return False
    ctx = {"tenant_id": "test_tenant"}
    result = execute_action("validate_cnpj_modulo_11", base_payload, ctx)
    
    assert result["action"] == "validate_cnpj_modulo_11"
    assert result["valid"] is False
    assert "timestamp" in result

def test_b2b_actions_edge_cases():
    """Test tax calculation and wholesale tier logic with boundary values."""
    ctx = {}
    
    # Test Tax Calculation
    tax_res = execute_action("calculate_tax_substitution_margin", 
                             {"base_price": 100.0, "customer_state": "RJ", "is_tax_exempt": False}, ctx)
    assert tax_res["tax_amount"] == 19.0
    assert tax_res["final_price"] == 119.0
    
    # Test Wholesale Tier
    tier_res = execute_action("apply_b2b_wholesale_tier", 
                              {"base_price": 1000.0, "wholesale_tier_id": "tier_diamond_15"}, ctx)
    assert tier_res["discount_applied"] == 0.15
    assert tier_res["wholesale_price"] == 850.0
    
    # Test Unsupported Action
    err_res = execute_action("unknown_action", {}, ctx)
    assert err_res["status"] == "error"

def test_handle_webhook_logic():
    """Test webhook processing with HMAC verification."""
    payload = {"total": 200.0, "shipping_address": {"state": "MG"}}
    ctx = {"webhook_secret": "super_secret_key"}
    
    result = handle_webhook("order.created", payload, ctx)
    
    assert result["handled"] is True
    assert result["signature_verified"] is True
    assert result["tax_adjustment"]["tax_amount"] == 36.0  # 200 * 0.18
    assert result["tax_adjustment"]["final_price"] == 236.0

def test_boundary_and_invalid_values():
    """Test resilience against zero values and malformed inputs."""
    ctx = {}
    
    # Zero price tax calculation
    zero_tax = execute_action("calculate_tax_substitution_margin", 
                              {"base_price": 0.0, "customer_state": "SP"}, ctx)
    assert zero_tax["tax_amount"] == 0.0
    
    # Empty CNPJ
    invalid_cnpj = execute_action("validate_cnpj_modulo_11", {"customer_cnpj": ""}, ctx)
    assert invalid_cnpj["valid"] is False
    
    # Malformed webhook payload
    webhook_res = handle_webhook("payment.failed", {}, ctx)
    assert webhook_res["handled"] is True
    assert webhook_res["action_required"] == "notify_b2b_account_manager"
    
    # Invalid tier ID
    tier_res = execute_action("apply_b2b_wholesale_tier", 
                              {"base_price": 100.0, "wholesale_tier_id": "invalid"}, ctx)
    assert tier_res["discount_applied"] == 0.0
    assert tier_res["wholesale_price"] == 100.0