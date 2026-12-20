# Working notes

Early ideas and excerpts from design discussions. Some questions have since been explored in [Experiment 000](experiments/000-matching-collateral/README.md). See the [project overview](README.md) for current conclusions.

# 1. Establish what we're inventing
I see three potentially independent innovations in your project.

| Research area | Objective | Priority |
|---|---|---|
| Price discovery | Establish economically credible asset prices on-chain | Highest |
| Liquidation economics | Make incorrect liquidation costly and recoverable | Highest |
| CDP architecture | Efficiently manage large numbers of positions using exponential tiers | High |

I'd concentrate on the first two together, then integrate the third.

The fundamental research question I'd pursue is:

> Can a decentralized lending protocol discover the value of its collateral through financially binding disagreements between participants, while maintaining solvency without an external price oracle?

That's a much more ambitious project than improving conventional liquidations.

# 2. Revisit your original mechanism from first principles

There's something in your original notes that neither LLM implementation adequately captures.

Your example starts with three participants:

| Participant | USD | MINA | Debt |
|---|---:|---:|---:|
| U1 — Borrower | 0 | 100 locked | $50 |
| U2 — Rescuer | 100 | 100 | 0 |
| U3 — Liquidator | 100 | 100 | 0 |

After the manipulation and rescue, your intended state is:

| Participant | USD | MINA | Debt |
|---|---:|---:|---:|
| U1 — Borrower | 0 | 100 locked | $50 |
| U2 — Rescuer | 70 | 200 | 0 |
| U3 — Liquidator | 130 | 0 | 0 |

At a real MINA price of $0.70:

| Participant | Starting wealth | Ending wealth | Profit |
|---|---:|---:|---:|
| Borrower | $20 | $20 | $0 |
| Rescuer | $170 | $210 | +$40 |
| Liquidator | $170 | $130 | −$40 |
| Protocol | — | — | $0 |

This is particularly interesting because:

- The borrower is completely restored.
- The rescuer earns a substantial profit.
- The liquidator suffers a substantial loss.
- No additional money is printed.
- The protocol incurs no bad debt in this example.

The liquidator's own collateral finances the rescue.

That's the property I would investigate first. Both subsequent implementations lost it.

There is also an unresolved mathematical detail here. Your final balances imply the rescuer purchases 100 MINA for $30, even though the notes describe an implied $0.70 price. We need to derive exactly how those two prices relate.


# 3. Build a research program around the mechanism

I'd proceed in five phases.

### Phase 1 — Mathematical specification

Define every participant, obligation and possible outcome.

- What does initiating a liquidation cost?
- How much collateral must the liquidator contribute?
- What exactly is the financial instrument created?
- Who can purchase it?
- How is the rescue price determined?
- What happens if nobody rescues?
- How does an honest liquidator profit?
- Under what conditions does the protocol become insolvent?

The deliverable would be a mathematical model with explicit payoff equations.

### Phase 2 — Economic simulation


# My overall recommendation

I'd treat this as a financial mechanism-design research project first and a blockchain engineering project second.

The most valuable outcome at this stage would be discovering a simple mathematical mechanism that simultaneously satisfies four properties:

1. Honest liquidation is profitable.
2. Incorrect liquidation is costly.
3. Rescuing incorrectly liquidated borrowers is profitable.
4. The system conserves assets and remains solvent.

If we can establish those properties under realistic assumptions, I think you'll have something genuinely worth building.
