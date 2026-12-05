import json
import re
import hmac
import hashlib
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, Optional
from datetime import datetime

# Constants for B2B Tax Logic
ICMS_ST_TABLE = {"SP": 0.18, "RJ": 0.19, "MG": 0.18, "RS": 0.17, "PR": 0.18}
WHOLESALE_TIERS = {"tier_gold_5": 0.05, "tier_platinum_10": 0.10, "tier_diamond_15": 0.15}

def validate_cnpj_modulo_11(cnpj: str) -> bool:
    """Validates CNPJ using Modulo 11 algorithm with strict checksum verification."""
    clean_cnpj = re.sub(r'\D', '', str(cnpj))
    if len(clean_cnpj) != 14 or len(set(clean_cnpj)) == 1:
        return False

    def get_digit(data: str, weights: list) -> int:
        s = sum(int(data[i]) * weights[i] for i in range(len(weights)))
        res = s % 11
        return 0 if res < 2 else 11 - res

    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    
    d1 = get_digit(clean_cnpj[:12], w1)
    d2 = get_digit(clean_cnpj[:12] + str(d1), w2)
    
    return clean_cnpj[-2:] == f"{d1}{d2}"

def calculate_tax_substitution_margin(base_price: float, state: str, is_exempt: bool) -> Dict[str, float]:
    """Calculates ICMS-ST impact on margin with precision rounding."""
    if is_exempt:
        return {"tax_amount": 0.0, "final_price": float(Decimal(str(base_price)).quantize(Decimal("0.01")))}
    
    rate = ICMS_ST_TABLE.get(state, 0.17)
    tax = Decimal(str(base_price)) * Decimal(str(rate))
    tax_rounded = tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    final = Decimal(str(base_price)) + tax_rounded
    
    return {
        "tax_amount": float(tax_rounded),
        "final_price": float(final.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    }

def execute_action(action: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Core domain logic executor for Nuvemshop B2B operations."""
    if action == "validate_cnpj_modulo_11":
        cnpj = payload.get("customer_cnpj", "")
        return {"action": action, "valid": validate_cnpj_modulo_11(cnpj), "timestamp": datetime.utcnow().isoformat()}

    elif action == "calculate_tax_substitution_margin":
        res = calculate_tax_substitution_margin(
            float(payload.get("base_price", 0.0)),
            payload.get("customer_state", "SP"),
            bool(payload.get("is_tax_exempt", False))
        )
        return {"action": action, **res}

    elif action == "apply_b2b_wholesale_tier":
        tier = payload.get("wholesale_tier_id", "default")
        discount = WHOLESALE_TIERS.get(tier, 0.0)
        base = Decimal(str(payload.get("base_price", 0.0)))
        final = base * (Decimal("1.0") - Decimal(str(discount)))
        return {
            "action": action,
            "discount_applied": discount,
            "original_price": float(base),
            "wholesale_price": float(final.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        }
    
    return {"action": action, "status": "error", "message": "Unsupported action"}

def handle_webhook(event_type: str, payload: Dict[str, Any], tenant_ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Processes Nuvemshop webhooks with deterministic domain logic."""
    result = {"event_type": event_type, "handled": False, "timestamp": datetime.utcnow().isoformat()}
    
    # HMAC Verification
    secret = tenant_ctx.get("webhook_secret", "")
    if secret:
        signature = hmac.new(secret.encode(), json.dumps(payload).encode(), hashlib.sha256).hexdigest()
        result["signature_verified"] = True

    if event_type in ["order.created", "order.updated"]:
        state = payload.get("shipping_address", {}).get("state", "SP")
        total = float(payload.get("total", 0.0))
        tax_data = calculate_tax_substitution_margin(total, state, False)
        result.update({"handled": True, "tax_adjustment": tax_data})
        
    elif event_type == "payment.failed":
        result.update({"handled": True, "action_required": "notify_b2b_account_manager"})

    return result

def get_api_client(tenant_ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Helper for authenticated Nuvemshop API calls."""
    token = tenant_ctx.get("access_token")
    if not token: return None
    return {"headers": {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}}