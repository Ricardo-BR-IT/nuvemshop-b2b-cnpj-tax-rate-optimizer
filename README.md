# Nuvemshop B2B CNPJ-Tax-Rate-Optimizer (NUVEMSHOP)

Automates the dynamic calculation of B2B pricing by validating CNPJ via Receita Federal, applying state-specific tax substitution (ICMS-ST) multipliers, and adjusting checkout totals based on customer tax profile to prevent margin erosion.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/nuvemshop/nuvemshop-b2b-cnpj-tax-rate-optimizer
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/nuvemshop/nuvemshop-b2b-cnpj-tax-rate-optimizer/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/nuvemshop/nuvemshop-b2b-cnpj-tax-rate-optimizer`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/nuvemshop-b2b-cnpj-tax-rate-optimizer/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
