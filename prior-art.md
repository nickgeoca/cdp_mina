# Prior art for CDP Fold

**Frankencoin is the closest match to the [original MINA example](cdp).** Both put the challenger's own collateral up for sale. A third party can buy that collateral and protect the borrower’s position. The most useful comparison is what happens when nobody buys.

This review covers published research and protocol documentation. It does not establish who conceived an idea first or whether any particular implementation is novel.

## Frankencoin and the original proposal

The [Frankencoin thesis, chapter 2](https://app.frankencoin.com/thesis-frankencoin.pdf#page=32) records a conference version by Basile Maire and Luzius Meisser dated June 3, 2022. The comparison below uses the [current auction documentation](https://docs.frankencoin.com/positions/auctions.md). Individual implementation details may have changed since 2022.

| Question | Frankencoin | CDP Fold |
|---|---|---|
| What does the challenger risk? | The challenger posts the same asset as the borrower for the amount challenged. | The original example puts up 100 MINA against 100 locked MINA, plus $20. [Experiment 000](experiments/000-matching-collateral/README.md) also reserves the remaining $30 of debt. |
| How can someone defend the position? | Buy the challenger’s collateral at the position’s liquidation price during the fixed-price phase. | Buy the challenger’s MINA. The borrower keeps the original collateral and debt. The model tests three ways to set the purchase price. |
| What if nobody defends it? | A declining-price auction offers the borrower’s collateral. The challenger recovers the corresponding posted collateral under the settlement rules. | The original notes leave expiry open. In Experiment 000, the challenger must pay the full debt and receives the borrower’s collateral plus their own bond back. |
| Who bears a shortfall? | Settlement accounts for sale proceeds, challenger reward and assigned reserves. See [Frankencoin’s worked example](https://docs.frankencoin.com/reserve). | Once a proposal is funded, the challenger bears the loss on expiry. Nobody is required to initiate a losing proposal. |

### Why the difference matters

Suppose 100 MINA backs $50 of debt and MINA trades at $0.40. A challenger in Experiment 000 would pay $50 for $40 of collateral on expiry. Reserving the full $50 guarantees payment **after a challenge starts**. It leaves open who would start one. Frankencoin separates the challenger from the eventual buyer and lets the auction price fall.

The [original notes](cdp) also distinguish the rescue trade from the market valuation. The rescuer spends $30 for 100 MINA. At a market price of $0.70, the rescuer gains $40. The trade itself only demonstrates willingness to pay $0.30 per MINA. Likewise, an unanswered offer may reflect a lack of capital or time. Neither outcome alone establishes a market price.

## Related mechanisms

| Work | What it shares with CDP Fold | Where the comparison ends |
|---|---|---|
| [Miqado, Qin et al. (2023)](https://arxiv.org/abs/2303.15162) | An outside participant can help a borrower avoid immediate liquidation. | A supporter tops up the position under a reversible call option. In Experiment 000 the rescuer buys the challenger’s collateral. |
| [Curve LLAMMA](https://docs.curve.finance/developer/crvusd/llamma-explainer/) | Price bands and recovery as prices rebound are relevant to [cdp2.py](cdp2.py). | LLAMMA trades collateral against the borrowed asset across bands. The prototype groups positions by trigger price to track liquidation status. |
| [Liquity V2](https://docs.liquity.org/v2-faq/borrowing-and-liquidations) | A borrower may retain equity after liquidation. | The borrower can claim remaining collateral after a penalty. Restoring the original debt and collateral is a different outcome. |

## Which model is being compared?

- [cdp3.py](cdp3.py) and [SPEC.md](SPEC.md) settle the debt first and give the borrower a transferable buyback option. The spec’s reference to `cdp_ref.py` uses the earlier filename.
- [cdp4.py](cdp4.py) uses a reference price, fully funded competing bids and partial sales. A healthy bid gives the borrower a temporary right to sell.
- [Experiment 000](experiments/000-matching-collateral/README.md) returns to the matching MINA bond. The debt guarantee and three rescue prices are experimental choices. The original balances alone do not determine a general pricing rule.

## What to compare next

Use the same debt, collateral, price path and participant budgets for both Experiment 000 and a Frankencoin-style auction. Measure how often anyone initiates a challenge, how long capital stays locked, how much equity the borrower retains and who absorbs any loss. Include runs with no rescuer and runs where the challenger controls the rescuer. Count positions that nobody challenges alongside completed settlements.
