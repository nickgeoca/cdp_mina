# Experiment 000 · Matching collateral

## Human TL;DR

Imagine you borrow $50 against 100 MINA. Someone says your position should be liquidated. To act on that claim, they must put up 100 MINA of their own. A third party can buy their MINA and leave your loan intact. If nobody takes the offer, the challenger has to pay off your debt and take your MINA.

We want to know whether this gives people a reason to challenge risky loans and leave healthy ones alone. A rule that scares everyone away could look safe while bad debt accumulates. One round can show who has an incentive to act, but it cannot establish that a whole lending market stays solvent.

**Proposed · [Review before running](../README.md).** Should we count a rule as successful if it rewards timely liquidation but nobody wants to act after the collateral falls below the debt?

## Observe

In the [original example](../../cdp), the borrower ends up with the same 100 MINA and $50 debt. The rescuer pays a net $30 for the liquidator’s 100 MINA. The example leaves two choices open. How should that purchase price be set, and what happens if nobody buys?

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

After review, run from the repository root.

```sh
python3 experiments/000-matching-collateral/cdp.py
python3 experiments/000-matching-collateral/cdp.py --test
```

## Analysis

Pending the documented run.

## Conclusion

Pending analysis and joint review.
