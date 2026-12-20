# CDP Fold

> Can a decentralized lending protocol discover the value of its collateral through financially binding disagreements between participants, while maintaining solvency without an external price oracle?

The [original MINA example](cdp) asks what happens if a liquidator has to put up as much MINA as the borrower pledged. A rescuer could buy the liquidator’s MINA and restore the borrower’s collateral and debt. The liquidator would then bear the cost of undervaluing the collateral.

This is a research hypothesis. The [prior-art review](prior-art.md) compares it with Frankencoin and related mechanisms. The experiments below explore different ways to settle that disagreement.

## Research priorities

| Research area | Question | Priority |
|---|---|---|
| Price discovery | What can an enforceable trade tell us about collateral value? | Highest |
| Liquidation economics | Can we reward necessary liquidations and make mistakes costly and reversible? | Highest |
| CDP architecture | Can we account for many positions efficiently using exponential price tiers? | High |

Study price discovery and liquidation incentives together first. A protocol may only need to determine whether collateral value crosses a threshold. That would still leave the question of how to discover a market price.

## What would count as success?

A single mechanism should satisfy all four properties under the same stated assumptions.

1. **Honest liquidation is profitable.** A liquidator can earn more than the cost of capital and execution by closing an unhealthy position. Identify who covers a shortfall if collateral is already worth less than the debt.
2. **Incorrect liquidation is costly.** Challenging a healthy position creates an expected loss for the initiator, even when we combine the profits of accounts they control.
3. **Rescue is profitable.** An independent participant can earn a net return by restoring a wrongly challenged borrower’s collateral and debt.
4. **Assets are conserved and the system remains solvent.** Account for every transfer, mint and burn. Separately verify that outstanding obligations can be covered, including after a crash.

## What the current experiment tells us

In [Experiment 000](experiments/000-matching-collateral/README.md), one rule sets the cost of buying the liquidator’s bond at four-thirds of the debt. For 100 MINA backing $50 of debt, that costs about $66.67.

- At **$0.60 per MINA**, the liquidator can pay $50 for $60 of collateral and earn $10.
- At **$0.70 per MINA**, a rescuer can buy the liquidator’s 100 MINA for $66.67, earn about $3.33 and restore the original CDP.
- At **$0.40 per MINA**, paying $50 for $40 of collateral loses $10. Who will volunteer to close the position?

These examples assume an informed, funded rescuer and zero transaction costs. Settlement never reads the market price. A rescue reveals willingness to buy at the specified price. Silence could mean the rescuer lacked funds or missed the deadline.

**Next experiment:** let the liquidator and rescuer share a wallet, then compare their combined profit with the outcome when an independent rescuer competes. Repeat with limited funds and missed deadlines. Record whether the borrower was restored and how much debt remains uncovered.

Run the worked examples and tests with Python 3.

```sh
python3 experiments/000-matching-collateral/cdp.py
python3 experiments/000-matching-collateral/cdp.py --test
```

## Architecture after the economics

Return to the [event history prototype](cdp.py) and [exponential tiers](cdp2.py) once the settlement rules are clear. Investigate aggregate debt and collateral per tier, constant-size price updates, lazy settlement and fixed-point arithmetic. Compare the results with a position-by-position ledger, especially when a price crosses many tiers at once.

## Other experiments

- [cdp3.py](cdp3.py) and [SPEC.md](SPEC.md) explore a transferable buyback option after debt settlement.
- [cdp4.py](cdp4.py) explores funded competing bids, position restoration and partial liquidation.
