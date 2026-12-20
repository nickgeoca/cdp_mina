# Futures-Rescue CDP (FR-CDP) — spec v0

**Status:** concept, chain-agnostic. Reference model: `cdp_ref.py` (`python3 cdp_ref.py`).
**One line:** liquidation is a sale that hands the borrower a repurchase claim, not a seizure.

## 1. Problem

In an oracle-priced CDP, a liquidation at price `p` lets the liquidator repay debt `D` and take
collateral `C` worth `C·p > D`. A manipulator who pushes the reported price down captures
`C·(p_true − p)`, while the borrower loses the whole position. The oracle error is a permanent
transfer of wealth.

## 2. Mechanism

Liquidation is a **swap at the observed price** plus a **claim**:

- Trigger: positions sit in a tier `a` with trigger price `q_a = p_base · f^a`. A position is
  liquidatable iff `tick(p) < a`, where `tick(p) = floor(log_f(p / p_base))`.
  Liquidatable tiers are a contiguous suffix of the ladder, so status is derived from one
  integer. No traversal, no per-position health check.
- At open, `D ≤ θ · C · q_a`. `θ` is the max-debt fraction with respect to the trigger price.
- **LIQUIDATE(pos, buyer)**: `P0 = C · p_s` at the observed price `p_s`. Buyer pays `P0`.
  Proceeds retire `D`; if `P0 ≥ D`, excess `P0 − D` goes to the owner; if `P0 < D`, the shortfall
  `D − P0` is booked as `bad_debt` and the debt is extinguished. The buyer receives `C`, locked,
  and is **short** a claim. The owner receives the claim.
- **Claim**: pay `K = P0 · (1 + κ)` before expiry, receive `C` back. Transferable.
- **Rescue market**: anyone may buy the claim from the borrower for a premium `P` and exercise it.
  `K + P` is the market's implied value of `C`; the implied price is `(K + P) / C`.
- **EXERCISE(claim, payer)**: payer pays `K` to the short; the short's locked `C` is released to
  the payer. **EXPIRE**: after `expiry`, locked `C` returns to the short and the claim dies.
- **REPAY(pos, payer, amount)**: partial/full debt repayment; full repayment returns `C` to owner.

## 3. Why it caps manipulation

If a manipulator crashes `p_s` and buys, the claim caps their upside when the claim is exercised:
they receive `K` for `C`, so profit is `K − P0 = κ·P0`, not `C·(p_true − p_s)`. The recovery upside
accrues to whoever holds the claim (borrower or rescuer).

**Load-bearing caveat:** if the claim expires unexercised, the short keeps `C` and the windfall
returns. In a deep crash with no rescuer, attacker profit can *exceed* the baseline (demo below:
+30.00 vs +20.87). The mechanism works only with a functioning claim market. This is the main
open risk, not a detail.

## 4. State (abstract)

`agents {mina, locked_mina, usd}` · `positions {id, owner, tier, C, D, liquidated, claim_id}` ·
`claims {id, pos, holder, short, C, strike K, expiry}` · `tick k, price, time` · `bad_debt`.

## 5. Invariants (checked after every operation)

1. MINA conservation: `Σ free + Σ locked + Σ position.C == genesis_mina`.
2. USD: `Σ usd == genesis_usd + Σ debt + bad_debt`.
3. Claim coverage: for every open claim, `locked(short) ≥ claim.C`.
4. Liquidation only when `tick < tier`; `D ≤ θ·C·q_a` for every open position.
5. No negative balances; no liquidated position holds collateral.

Reference model: 3,000-step fuzz (611 opens, 514 liquidations, 89 rescues, 598 repayments,
422 expiries), **0 violations**.

## 6. Demo — one position, true price 0.80

Setup: `C=100`, tier 23 (`q=0.7884`), `D=59.13`, `θ=0.75`, `κ=0.05`, `TTL=8`.
P&L is measured against pre-attack net worth (`20.87`). Baseline = standard CDP (repay `D`, seize `C`).

| case | victim | attacker | rescuer | bad debt | baseline attacker |
|---|---|---|---|---|---|
| mild crash 0.75, rescued | −3.88 | +3.75 | +0.13 | 0 | +20.87 |
| deep crash 0.50, rescued | +3.88 | +2.50 | +2.75 | 9.13 | +20.87 |
| mild crash 0.75, expires | −5.00 | +5.00 | — | 0 | +20.87 |
| deep crash 0.50, expires | −20.87 | +30.00 | — | 9.13 | +20.87 |

## 7. Parameters and the calibration question

`f` (step), `p_base`, `θ` (max debt at trigger), `κ` (rescue fee), `TTL`.
The buyer's buffer is `D·(1/θ − 1)`; the buyer's cost is the short call's value. Liquidation is
viable only if `buffer ≳ value(short claim)`. `κ` and `θ` must be calibrated together; v0 does
not solve this.

## 8. Open questions / out of scope

- Rescue market depth and why rescuers show up (demo rescuer earns the haircut only).
- Expiry cliff: perpetual claim, longer TTL, or protocol-held claim so expiry cannot restore the windfall.
- Bad-debt waterfall: reserve, socialization, or a senior claim on the collateral.
- Tier bunching and cascade risk; interest/fees; multi-collateral; oracle source (this is
  oracle-error-tolerant, not oracle-free).
- On-chain encoding: EVM can store one tick word and derive status in O(1); claims as ERC-721.

## 9. Prior-art delta

Discrete bands + swap liquidation: Curve crvUSD/LLAMMA. Counterparty absorption: Liquity stability
pool. Auction liquidation: Maker Clipper. AMM-only pricing: ZAI (proposed), Ajna, Morpho.
**Novel piece:** the buyer of liquidated collateral automatically writes a call at the sale price
to the borrower, and a market for that claim prices the oracle error.
