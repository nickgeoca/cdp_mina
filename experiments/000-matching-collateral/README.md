# Experiment 000 · Matching collateral

## Human TL;DR

Imagine you borrow $50 against 100 MINA. Someone says your position should be liquidated. To act on that claim, they must put up 100 MINA of their own. A third party can buy their MINA and leave your loan intact. If nobody takes the offer, the challenger has to pay off your debt and take your MINA.

**Only the fixed price rule rewarded liquidation in the intended range and deterred it above that range.** That depended on an informed rescuer with enough cash. At $0.70 per MINA, the same challenge lost $3.33 when rescued and earned $20 when nobody could buy. Below $0.50, all three rules gave the liquidator a reason to walk away.

Keep the fixed rule as a baseline and test whether rescue is reliable enough to protect borrowers. [Review question](../README.md) — should the next experiment measure how often an independent rescuer can afford to act before the deadline?

## Observe

In the [original example](../../originals/cdp), the borrower ends up with the same 100 MINA and $50 debt. The rescuer pays a net $30 for the liquidator’s 100 MINA. The example leaves two choices open. How should that purchase price be set, and what happens if nobody buys?

## Question

Can a matching collateral requirement and a fixed settlement rule make it profitable to liquidate a risky loan, costly to challenge a healthy loan and profitable to rescue it, without consulting an external price oracle?

## Hypothesis

At least one purchase price rule will give an informed liquidator a reason to act while the collateral still covers the debt but falls below the maintenance threshold. Above that threshold, an independent rescuer should profit by buying the liquidator’s bond, leaving the borrower whole and the liquidator worse off than if they had abstained.

It would surprise us if a liquidator could profitably challenge a healthy loan just by changing the quote, even with a funded rescuer ready to act. It would also be surprising if a liquidator voluntarily paid the full debt for collateral worth less than that debt.

## Experiment

Use [cdp.py](cdp.py) for a single round with one borrower, one liquidator, one rescuer and one collateral asset. Exclude interest, governance, price tiers, external settlement oracles and protocol reserves. Ignore fees and the cost of locking capital.

1. **Set up the loan.** Lock 100 MINA against debt `D = $50`. Use `4D/3` as the maintenance threshold. Each other participant starts with $100 and 100 MINA.
2. **Fund the challenge.** Start with a quote of $0.20 per MINA. The liquidator posts 100 MINA and a deposit `B = $20`, and reserves the remaining $30 to cover expiry. Abstaining earns zero.
3. **Compare three purchase prices.** Set the total price `K` for the liquidator’s 100 MINA to `D − B`, `D + B` or `4D/3`. The first fits the original balances. The second reverses how the quote affects the price. The third removes the liquidator’s influence over it.
4. **Resolve the challenge.** Before the four-step deadline, a funded rescuer buys if they value the bond above `K`. Release the liquidator’s USD and restore the original loan. Otherwise, at expiry burn `D`, return the bond and transfer the borrower’s MINA to the liquidator.
5. **Trace the payoffs.** For each rule, vary quotes from $0.01 to $0.49 and market values from $0 to $1 per MINA in one-cent steps. Start with accurate beliefs. Then examine mistaken valuations and a missing or underfunded rescuer. Only the evaluation uses the market price to measure wealth.
6. **Evaluate participation.** Derive each participant’s payoff on rescue and expiry. Compare the best available quote with abstention across the healthy, risky and insolvent ranges. Check conservation of MINA, USD burned against debt retired, and any remaining shortfall. Separate a funded settlement from the decision to initiate it.

To reproduce the run from the repository root, use the model from commit `f311233` and the accompanying [participation analysis](analyze.py).

```sh
python3 experiments/000-matching-collateral/cdp.py
python3 experiments/000-matching-collateral/cdp.py --test
python3 experiments/000-matching-collateral/analyze.py
```

## Analysis

All eight tests passed. The payoff grid covered 14,847 combinations of three rules, 49 quotes and 101 market prices. The model checked MINA conservation, USD balances including burned funds, and debt retirement. Those checks apply to initiated challenges. The participation analysis separately asks whether anyone would initiate one.

### Who gains from each outcome?

Let `V` be the market value of 100 MINA, `D` the debt and `K` the price of the matching bond. Amounts below are changes in wealth. The borrower starts with signed equity `V − D`, so relief from negative equity counts as a gain even if no cash changes hands.

| Outcome | Borrower | Rescuer | Liquidator |
|---|---:|---:|---:|
| No challenge | 0 | 0 | 0 |
| Rescue | 0 | V − K | K − V |
| Expiry | D − V | 0 | V − D |

An informed, funded rescuer buys only when `V > K`. At equality the offer expires. That makes a challenge profitable exactly when `D < V ≤ K`. The deposit affects the outcome only through the choice of K because the liquidator commits the full debt under every rule.

### Can the challenger choose a profitable quote?

For each market price we took the most profitable of the 49 quotes and compared it with earning zero by abstaining. The ranges below include both endpoints on the one-cent grid.

| Rule | MINA prices with a profitable challenge | Best challenge at $0.70 | Interpretation |
|---|---|---:|---|
| D − B | None | −$21.00 | Even a timely challenge loses money. |
| D + B | $0.51–$0.99 | +$20.00 | A larger deposit can price the rescuer out of a healthy loan. |
| 4D/3 | $0.51–$0.66 | −$3.33 | The quote cannot change the rescue price. |

The original $0.20 quote under D − B reproduced the $40 transfer from liquidator to rescuer at $0.70. The best available quote under that rule was $0.01, which reduced the loss to $21. A voluntary liquidator would decline both.

Under D + B, a $0.20 quote makes the bond cost exactly $70. The rescuer breaks even and abstains, so the liquidator pays $50 for $70 of collateral. A $0.21 quote makes rescue strictly unprofitable and produces the same result.

### Where the fixed rule breaks down

- **Missing capital.** At $0.70, a rescuer with $100 bought the bond for $66.67 and restored the loan. A rescuer with $66 could not. The borrower lost $20, just as when the rescuer was offline.
- **Mistaken valuation.** When the rescuer believed MINA was worth $0.80 but it was worth $0.20, they lost $46.67. The restored loan still owed $50 against $20 of collateral.
- **No willing liquidator.** At $0.40 the fixed rule would cost the liquidator $10 on expiry. Abstaining leaves a $10 shortfall. Across all rules the largest unchallenged shortfall was $50 at a zero market price.

The first case gives a threshold for the next test. At $0.70, let `r` be the probability of rescue. The liquidator’s expected profit is `20 × (1 − r) − (10/3) × r`. Rescue must succeed **more than 6 times in 7** to make this challenge strictly unprofitable. This is a calculation for one price and zero fees. The experiment did not measure real rescue frequency.

## Conclusion

The fixed rule supports the hypothesis for solvent positions with an informed, funded and independent rescuer. It rewards liquidation between debt and maintenance value and makes a challenge above maintenance costly. At exactly the maintenance value, the rescuer abstains and liquidation is profitable.

None of the rules gives a voluntary liquidator a profit below debt value. A fully funded challenge guarantees repayment once initiated, but the protocol still needs a way to cover losses when nobody acts. The experiment establishes neither market-wide solvency nor a reliable market price.
