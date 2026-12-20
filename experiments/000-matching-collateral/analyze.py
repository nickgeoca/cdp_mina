"""Compare each price rule's best funded challenge with abstaining."""
from fractions import Fraction as F

from cdp import RULES, run


def report(rule):
    signs = {"profit": [], "tie": [], "loss": []}
    worst_gap = F(0)
    for cents in range(101):
        price = F(cents, 100)
        best = max(run(rule, F(q, 100), price, price)[1][2] for q in range(1, 50))
        signs["profit" if best > 0 else "loss" if best < 0 else "tie"].append(cents)
        if best <= 0:  # Assume no challenge when indifferent.
            worst_gap = max(worst_gap, 50 - 100 * price)
    print(rule, "best challenge vs abstention (MINA price in cents)")
    for label, prices in signs.items():
        print(f"  {label}: {prices}")
    print(f"  Largest unchallenged shortfall: ${worst_gap}")


if __name__ == "__main__":
    for rule in RULES:
        report(rule)
    print("Fixed rule at $0.70, quote $0.20")
    for case, kwargs in [("funded", {}), ("absent", {"offline": True}),
                         ("underfunded", {"rescuer_usd": 66})]:
        m, pnl = run("fixed", ".20", ".70", ".70", **kwargs)
        print(case, m.state, f"liquidator ${float(pnl[2]):+.2f}")
