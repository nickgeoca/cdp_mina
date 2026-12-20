"""One-shot collateral exchange experiment. Run python3 experiments/000-matching-collateral/cdp.py [--test].

U3 posts C MINA and a USD deposit B = quote * C. The rest of debt D
is reserved in U3's wallet so expiry can always burn D. U2 may buy U3's
MINA for K before the deadline, restoring U1's exact CDP and releasing B.
Otherwise U3 buys U1's collateral for D and gets its own bond back.

Compare K = D-B (fits the original balances) with K = D+B (allows a
profitable unchallenged liquidation interval). A third rule fixes K at
4D/3, the maintenance value, independent of the proposer's quote. This
protects positions above maintenance only with an informed, funded rescuer.
Below debt value, a rational buyer still prefers to abstain.
The quote is a contract parameter, not a verified price. No oracle, reserve,
interest, fees or new issuance. This starts after origination, so the
borrowed USD already circulates. Solvency of an unclosed CDP is not assured.

Each round has three distinct roles. Authenticated calls, immediate liquidity
and timely execution are assumptions. A related rescuer can neutralize the
penalty. No rescue does not prove that the collateral is cheap.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import sys
import unittest


def amount(x):
    return F(str(x))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


@dataclass
class Wallet:
    usd: F
    mina: F
    reserved: F = F(0)

    @property
    def available(self):
        return self.usd - self.reserved


RULES = {
    "minus": lambda debt, deposit: debt - deposit,
    "plus": lambda debt, deposit: debt + deposit,
    "fixed": lambda debt, deposit: debt * F(4, 3),
}


class Exchange:
    def __init__(self, rule="minus", collateral=100, debt=50,
                 buyer_usd=100, buyer_mina=100, rescuer_usd=100, window=4):
        require(rule in RULES, "unknown strike rule")
        require(type(window) is int and window > 0, "invalid window")
        self.rule, self.window = rule, window
        self.c, self.d = amount(collateral), amount(debt)
        self.buyer = Wallet(amount(buyer_usd), amount(buyer_mina))
        self.rescuer = Wallet(amount(rescuer_usd), F(100))
        require(min(self.c, self.d) > 0, "empty CDP")
        require(min(self.buyer.usd, self.buyer.mina, self.rescuer.usd) >= 0,
                "negative balance")
        self.initial_usd = self.buyer.usd + self.rescuer.usd
        self.initial_mina = self.c + self.buyer.mina + self.rescuer.mina
        self.locked, self.debt = self.c, self.d
        self.bond = self.deposit = self.burned = F(0)
        self.strike = None
        self.now = 0
        self.deadline = None
        self.state = "open"
        self.check()

    def propose(self, quote):
        require(self.state == "open", "round already started")
        b = amount(quote) * self.c
        require(0 < b < self.d, "quote must be positive and below debt per MINA")
        require(self.buyer.available >= self.d and self.buyer.mina >= self.c,
                "buyer must cover debt and post matching MINA")
        self.deposit, self.bond = b, self.c
        self.buyer.usd -= b
        self.buyer.reserved = self.d - b
        self.buyer.mina -= self.c
        self.strike = RULES[self.rule](self.d, b)
        self.deadline = self.now + self.window
        self.state = "pending"
        self.check()

    def advance(self, steps=1):
        require(type(steps) is int and steps > 0, "invalid time increment")
        self.now += steps

    def rescue(self):
        require(self.state == "pending" and self.now < self.deadline,
                "no active rescue right")
        require(self.rescuer.available >= self.strike, "insufficient rescue funds")
        self.rescuer.usd -= self.strike
        self.rescuer.mina += self.bond
        self.buyer.usd += self.deposit + self.strike
        self.buyer.reserved = self.bond = self.deposit = F(0)
        self.state = "restored"
        self.check()

    def expire(self):
        require(self.state == "pending" and self.now >= self.deadline,
                "no expired proposal")
        self.burned = self.deposit + self.buyer.reserved
        self.buyer.usd -= self.buyer.reserved
        self.buyer.mina += self.bond + self.locked
        self.buyer.reserved = self.bond = self.deposit = F(0)
        self.locked = self.debt = F(0)
        self.state = "closed"
        self.check()

    def check(self):
        a, r = self.buyer, self.rescuer
        assert min(a.available, r.available, a.mina, r.mina, a.reserved,
                   self.deposit, self.bond, self.locked, self.debt, self.burned) >= 0
        assert a.usd + r.usd + self.deposit + self.burned == self.initial_usd
        assert self.locked + a.mina + r.mina + self.bond == self.initial_mina
        assert self.debt + self.burned == self.d
        assert (self.locked, self.debt) == ((0, 0) if self.state == "closed"
                                            else (self.c, self.d))
        pending = self.state == "pending"
        assert self.bond == (self.c if pending else 0)
        assert a.reserved + self.deposit == (self.d if pending else 0)


def run(rule, quote, belief, mark, rescuer_usd=100, offline=False):
    """Only the agent sees its belief. Mark is used solely for final P&L."""
    m = Exchange(rule, rescuer_usd=rescuer_usd)
    p = amount(mark)

    def wealth():
        # Signed equity, not limited-liability option value.
        return (m.locked * p - m.debt,
                m.rescuer.usd + m.rescuer.mina * p,
                m.buyer.usd + m.buyer.mina * p)

    before = wealth()
    m.propose(quote)
    if (not offline and m.rescuer.available >= m.strike
            and amount(belief) * m.bond > m.strike):
        m.rescue()
    else:
        m.advance(m.window)
        m.expire()
    pnl = tuple(end - start for start, end in zip(before, wealth()))
    assert sum(pnl) == 0
    return m, pnl


def demo():
    print("Original example | deposit $20, debt $50, bond 100 MINA")
    m, pnl = run("minus", ".20", ".70", ".70")
    print(f"Restored CDP: {m.locked} MINA / ${m.debt} debt")
    print(f"Rescuer: ${m.rescuer.usd}, {m.rescuer.mina} MINA")
    print(f"Liquidator: ${m.buyer.usd}, {m.buyer.mina} MINA")
    print("\nFixed $0.20 quote | USD changes in signed wealth")
    print("K        belief   mark   outcome      owner  rescuer  liquidator")
    for rule in RULES:
        for belief, mark in [(20,20), (40,40), (60,60), (70,70), (80,80),
                             (20,80), (80,20)]:
            m, pnl = run(rule, ".20", F(belief,100), F(mark,100))
            print(f"${float(m.strike):5.2f}    {belief/100:.2f}    {mark/100:.2f}   "
                  f"{m.state:10} {float(pnl[0]):+7.2f} {float(pnl[1]):+8.2f}"
                  f" {float(pnl[2]):+10.2f}")
    print("\nQuote selection at $0.70 with an informed, funded rescuer")
    for rule in RULES:
        choices = []
        for cent in range(1, 50):
            m, pnl = run(rule, F(cent, 100), ".70", ".70")
            choices.append((pnl[2], cent, m.state))
        gain, cent, state = max(choices, key=lambda x: x[0])
        print(f"{rule}: best proposal "
              f"${cent/100:.2f}, {state}, liquidator P&L {float(gain):+.2f}"
              " (abstaining earns $0)")
    print("At break-even the rescuer abstains. Marks never enter settlement.")


class Tests(unittest.TestCase):
    def test_original(self):
        m = Exchange()
        m.propose(".20")
        self.assertEqual((m.buyer.usd, m.buyer.available, m.buyer.mina), (80,50,0))
        m.rescue()
        self.assertEqual(m.buyer, Wallet(130,0))
        self.assertEqual(m.rescuer, Wallet(70,200))
        self.assertEqual((m.locked, m.debt), (100,50))
        self.assertRaises(ValueError, m.rescue)
        self.assertRaises(ValueError, m.propose, ".20")

    def test_deadline(self):
        m = Exchange(buyer_usd=50)
        m.propose(".20")
        self.assertRaises(ValueError, m.expire)
        m.advance(m.window)
        self.assertRaises(ValueError, m.rescue)
        m.expire()
        self.assertEqual(m.buyer, Wallet(0,200))
        self.assertEqual(m.burned, 50)
        self.assertRaises(ValueError, m.expire)

    def test_funding(self):
        for m in (Exchange(buyer_usd=49), Exchange(buyer_mina=99)):
            self.assertRaises(ValueError, m.propose, ".20")
            m.check()
        m = Exchange(rescuer_usd=29)
        m.propose(".20")
        self.assertRaises(ValueError, m.rescue)
        m.check()

    def test_invalid_quotes(self):
        m = Exchange()
        for q in (0, -.1, .50, .80):
            self.assertRaises(ValueError, m.propose, q)
            m.check()

    def test_illiquidity(self):
        for kwargs in (dict(offline=True), dict(rescuer_usd=29)):
            _, pnl = run("minus", .2, .7, .7, **kwargs)
            self.assertEqual(pnl, (-20,0,20))

    def test_mistaken_rescue(self):
        m, pnl = run("minus", .2, .8, .2)
        self.assertEqual(pnl, (0,-10,10))
        self.assertGreater(m.debt, m.locked * F(1,5))

    def test_fractional_lot(self):
        m = Exchange(collateral="3.25", debt="1.17")
        m.propose(".20")
        self.assertEqual(m.strike, F(52,100))
        m.advance(m.window - 1)
        m.rescue()

    def test_payoff_grid(self):
        for rule in RULES:
            for cent in range(1, 50):
                for value in range(0, 101):
                    p = F(value,100)
                    m, pnl = run(rule, F(cent,100), p, p)
                    k = {"minus": 50-cent, "plus": 50+cent, "fixed": F(200,3)}[rule]
                    expected = ((0,value-k,k-value) if value > k
                                else (50-value,0,value-50))
                    self.assertEqual(pnl, expected)
                    if rule == "minus":
                        self.assertLess(pnl[2], 0)
                    if rule == "fixed":
                        self.assertEqual(pnl[2] > 0, 50 < value <= F(200,3))


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=sys.argv[:1], verbosity=2)
    else:
        demo()
