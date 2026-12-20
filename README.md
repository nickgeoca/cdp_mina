# CDP Fold

**An ongoing investigation into whether borrowers can be protected from incorrect liquidations without an external price oracle.**

Imagine borrowing $50 against 100 MINA. Someone claims your collateral has fallen far enough in value to liquidate your loan. What if they had to put 100 MINA of their own up for sale first?

In the [original proposal](originals/cdp), a third party can buy the challenger’s MINA and leave your loan intact. If the challenger offered too low a price, they bear the loss. The hard part is making sure someone will act when the loan really is in trouble.

## Scientific method

> Observe → Question → Hypothesis → Experiment → Analysis → Conclusion

### Observe

A collateralized debt position (CDP) lets someone borrow against an asset. A falsely low price can trigger a sale of a healthy borrower’s collateral. Waiting too long during a real crash can leave the collateral worth less than the debt.

[Frankencoin and related work](prior-art.md) show how participants can challenge a valuation with their own funds at risk. A purchase tells us that someone was willing to pay the offered price. Silence is harder to interpret.

### Question

Can a lending protocol use financially binding disagreements to decide when to liquidate a loan and remain solvent without an external price oracle? Can those trades also reveal a market price?

### Hypothesis

Requiring the challenger to post matching collateral could make an incorrect liquidation costly while rewarding a timely one. We want one set of rules to satisfy all four conditions together.

1. Liquidators can profit from closing unhealthy loans.
2. Challenging a healthy loan carries an expected loss, even across accounts controlled by the same person.
3. Independent rescuers can profit by protecting borrowers from incorrect liquidation.
4. The protocol accounts for all assets and can cover its obligations after a crash.

### Experiment

[000 · Matching collateral](experiments/000-matching-collateral/README.md) compared three ways to price the challenger’s collateral. The simulation used one borrower, one liquidator and one rescuer. Settlement had no access to the market price.

[How we run experiments](experiments/README.md) · [Open questions](experiments/ideas.md)

### Analysis

Only the rule that priced the challenger’s collateral at four-thirds of the debt rewarded liquidation in the intended range and deterred it above that range with an informed, funded rescuer.

For the $50 loan at $0.70 per MINA, a challenger lost $3.33 if the rescuer acted and earned $20 otherwise. At that price, rescue must succeed **more than six times in seven** to make challenging the loan unprofitable. We have yet to measure how often rescuers can act. [See the payoff calculations](experiments/000-matching-collateral/README.md#analysis).

### Conclusion

Matching collateral can protect a healthy borrower under the assumptions tested. None of the three rules rewarded starting a liquidation once the collateral was worth less than the debt. Whether the protocol can stay solvent after a sudden crash remains open.

## Research notebook

The [working notes](notes.md) preserve the early reasoning. The [event history](originals/cdp.py) and [exponential tier](originals/cdp2.py) prototypes explore a separate question for later work. How can a price change affect many loans without updating every account individually?
