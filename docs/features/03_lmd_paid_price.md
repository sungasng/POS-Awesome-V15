# posa-0049 — LMD till receipts keep the price the customer paid

**Where:** `posawesome/posawesome/api/lpg_pricing.py` (`apply_tiered_pricing` → `_lmd_paid_rate`, `tier_rates_between`),
patch `posawesome.patches.add_lmd_paid_price_fields`.

## Rule
On a POS Profile named `LMD - <plant>`, a tiered line that carries **LMD Paid Rate** keeps that rate when it was the
LPG Outlet Price Tier price of **LMD Priced At (Territory)** at some moment between **LMD Priced From** (quote) and
**LMD Paid At** (payment). The rate history comes from the tier's Version log (Price Change Requests edit tiers in place;
the rate at a past moment is the *old* value of the first change after it). Otherwise — or on any other till — the line
prices at today's tier exactly as before.

## Fields
| Doctype | Field | Type |
|---|---|---|
| POS Invoice | `lmd_price_territory` | Data (read only) |
| POS Invoice | `lmd_priced_from` | Datetime (read only) |
| POS Invoice | `lmd_priced_to` | Datetime (read only) |
| POS Invoice Item | `lmd_paid_rate` | Currency (read only) |

## Live check (3 Dec 2026, LMD - Ikeja)
- Oworo-priced 12.5 kg line, paid 17,000 on 2 Dec → kept 17,000 (Ikeja tier today 21,250).
- Same line with a rate ERP never had (12,500) → priced 21,250 (Ikeja tier), marker `LPG-Tier:TIER-LPG-REFILL-Retail-Ikeja-0`.

## Tests
`/app/backend/tests/test_posa_0049_lmd_paid_price.py` (window, history parsing of `₦ 4,500.00`, LMD-only, fallback).
