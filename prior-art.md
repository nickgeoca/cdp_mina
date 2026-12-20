# Prior art for the original CDP designs

**Frankencoin is the closest match to the rescue trade in [cdp](originals/cdp).** The two Python prototypes explore a separate question. How can a price change affect many loans without immediately writing to every borrower’s account?

| Original file | Idea under study | Closest comparison reviewed |
|---|---|---|
| [cdp](originals/cdp) | Put the challenger’s own MINA at risk so a third party can rescue the borrower. | Frankencoin’s collateral challenges |
| [cdp.py](originals/cdp.py) | Reconstruct a borrower’s liquidation status from recorded events. | Liquity V1’s deferred accounting |
| [cdp2.py](originals/cdp2.py) | Group borrowers by geometrically spaced thresholds and record when a group crosses one. | Uniswap V3 ticks and Curve LLAMMA bands |

These comparisons describe overlap with published designs. They do not establish invention priority or novelty.

## cdp · Who puts up the collateral?

In the [original example](originals/cdp#L3-L25), U1 owes $50 against 100 MINA. At a quoted $0.20 per MINA, U3 puts up $20 and 100 MINA. After U2 trades the claim, U1 has the original loan back. U2 has gained 100 MINA and spent $30 net. U3 has given up 100 MINA and gained $30 net.

The notes ask whether the rescue implies a price of $0.70. The balances establish a purchase price of **$0.30 per MINA**. If MINA is worth $0.70 elsewhere, U2 gains $40 and U3 loses $40. The trade alone cannot tell us that outside price.

### Frankencoin comparison

The [Frankencoin thesis, chapter 2](https://app.frankencoin.com/thesis-frankencoin.pdf#page=32) records a conference version by Basile Maire and Luzius Meisser dated June 3, 2022. The table uses the [current auction documentation](https://docs.frankencoin.com/positions/auctions.md). The rules may have changed since that presentation.

| Feature | Original concept | Frankencoin |
|---|---|---|
| Oracle-independent liquidation | A goal in the notes. The price input remains open in cdp.py and explicit in cdp2.py. | Participants test a stored liquidation price through an auction. |
| Liquidator risks own collateral | U3 can lose money by selling MINA below market value. | A bidder can buy the challenger’s collateral at the stored price. |
| Matching collateral asset | U3 posts 100 MINA against U1’s 100 MINA. | The challenger supplies the same asset for the amount challenged. |
| Third-party rescue | U2 trades the proposed claim. | A bidder buys the challenger’s asset during the fixed-price phase. |
| Original borrower protected | The example restores U1’s debt and collateral. | A successful first-phase purchase leaves the defended portion of the position untouched. |
| Transferable futures-like instrument | The notes propose trading a claim called f1. Its exact rights remain open. | The bidder purchases collateral directly. |
| Liquidator commits USD alongside collateral | U3 contributes $20 in the example. | The challenge starts with collateral. Bidders supply the settlement currency. |
| Exponential CDP tiers | cdp2.py groups accounts by threshold. | Each position has a stored liquidation price. |
| Lazy liquidation accounting | The prototypes defer individual account checks. | The auction settles the challenged amount against a position. |

**What if nobody buys?** The notes speculate about what expiry reveals but leave the final balances unspecified. Frankencoin moves to a declining-price auction of the borrower’s collateral. Its [reserve documentation](https://docs.frankencoin.com/reserve) describes how the protocol handles settlement and losses. This is the main missing branch to specify before comparing solvency.

Two other designs help distinguish what a borrower keeps. In [Miqado (2023)](https://arxiv.org/abs/2303.15162), a supporter adds collateral to give the borrower time to recover. In [Liquity V2](https://docs.liquity.org/v2-faq/borrowing-and-liquidations), a liquidated borrower can claim surplus collateral after a penalty. In the MINA example, the borrower retains both the original collateral and the original debt.

## cdp.py · When does an account reflect a liquidation?

[liquidate() and user_collateral()](originals/cdp.py#L110-L132) separate recording a price from checking a borrower. The first appends a timestamped price. The second scans the borrower and price histories to determine whether the position crossed its threshold after its last update. A later price recovery can therefore leave a past liquidation visible.

[Liquity V1](https://github.com/liquity/dev) also defers account-level work. It tracks cumulative redistribution amounts and per-position snapshots to calculate collateral and debt owed to surviving borrowers. The MINA prototype asks a different historical question — did this borrower cross a threshold at any point?

The distinction matters for scaling. Appending a price is cheap, but reads still scan the event lists. The [earlier aggregation attempt](originals/cdp.py#L12-L33) also identifies the unresolved cost of totaling liquidated debt and collateral.

## cdp2.py · Which accounts share a threshold?

The [tier prototype](originals/cdp2.py#L97-L135) assigns a threshold of `l × f^a` to tier `a`. With the initial `f = 1.02`, adjacent thresholds differ by 2%. The [oracle update](originals/cdp2.py#L69-L83) walks linked tiers and records crossing times. A user compares the tier’s liquidation time with their own last update. Reopening a tier and clearing an individual borrower’s liquidation history are separate operations.

- [Uniswap V3, section 6](https://blog.uniswap.org/whitepaper-v3.pdf#page=5) uses geometrically spaced ticks to track where liquidity becomes active. CDP tiers use the same spacing idea to group borrowers by liquidation eligibility.
- [Curve LLAMMA](https://docs.curve.finance/developer/crvusd/llamma-explainer/) trades collateral across price bands as prices fall and can reverse those trades as prices recover. The prototype records changes in tier status and leaves the [liquidation swap](originals/cdp2.py#L86-L95) unfinished.

The design shifts work from individual borrowers to crossed tiers. A large price jump may still require many tier updates. The open question is whether those timestamps can reproduce the event history model’s decisions while keeping aggregate debt and collateral accurate.
