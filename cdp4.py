
# Astra 5.3's attempt at improving cdp.py/cdp2.py

"""Experimental MINA CDP. Run python3 cdp3.py or python3 cdp3.py --test.

A reference price can open an auction but cannot spend a bidder's money.
Bids escrow the full USD value of the lot. A healthy winning bid restores
the position and remains executable by its owner for a fixed window. A
distressed bid buys only enough to restore the target ratio, if possible.
Forced sales give the borrower a transferable call on the sold MINA.

All quantities are exact fractions. Time is independent of price updates.
This is a trusted simulation: caller names stand for authenticated accounts.
No interest, fees for bidding, slashing, oracle validation or automatic
keepers. A funded bid is a commitment, not proof of fair value. In
particular, related parties can delay liquidation by bidding on themselves.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
import sys
import unittest


def number(x):
    return F(str(x)) if isinstance(x, float) else F(x)


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass
class Wallet:
    usd: F = F(0)
    mina: F = F(0)


@dataclass
class Tier:
    collateral: F = F(0)
    debt: F = F(0)
    count: int = 0
    pending: int = 0


@dataclass
class Bid:
    buyer: str
    price: F
    escrow: F
    deadline: int


@dataclass
class Position:
    owner: str
    collateral: F
    debt: F
    tier: int
    bid: Bid | None = None
    restored: bool = False


@dataclass
class Claim:
    holder: str
    buyer: str
    collateral: F
    paid: F
    shortfall: F
    expiry: int

    @property
    def strike(self):
        # Reimburse the original loss before releasing recovery upside.
        return self.paid * F(105, 100) + self.shortfall


class CDP:
    step = F(102, 100)
    maintenance = F(4, 3)
    target = F(3, 2)
    challenge_time = 4
    quote_time = 3
    claim_time = 8

    def __init__(self, price=1, reserve=0):
        self.now = 0
        self.wallets = {}
        self.positions = {}
        self.tiers = defaultdict(Tier)
        self.claims = {}
        self.reserve = number(reserve)
        require(self.reserve >= 0, "negative reserve")
        self.bad_debt = F(0)
        self.initial_usd = self.reserve
        self.initial_mina = F(0)
        self.serial = 0
        self.set_price(price)

    def fund(self, name, usd=0, mina=0):
        usd, mina = number(usd), number(mina)
        require(name not in self.wallets and min(usd, mina) >= 0, "invalid account")
        self.wallets[name] = Wallet(usd, mina)
        self.initial_usd += usd
        self.initial_mina += mina

    @classmethod
    def tick(cls, price):
        """Largest a with step**a <= price, including exact boundaries."""
        price = number(price)
        require(price > 0, "nonpositive price")
        lo, hi = -1, 1
        while cls.step ** lo > price:
            lo *= 2
        while cls.step ** hi <= price:
            hi *= 2
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if cls.step ** mid <= price:
                lo = mid
            else:
                hi = mid
        return lo

    def set_price(self, price):
        self.reference_tick = self.tick(price)
        self.reference = number(price)

    def advance(self, steps=1):
        require(type(steps) is int and steps > 0, "invalid time increment")
        self.now += steps

    def _tier(self, collateral, debt):
        # Round the trigger upward so the ladder never delays eligibility.
        trigger = self.maintenance * debt / collateral
        a = self.tick(trigger)
        return a if self.step ** a == trigger else a + 1

    def _track(self, p, sign):
        t = self.tiers[p.tier]
        t.collateral += sign * p.collateral
        t.debt += sign * p.debt
        t.count += sign
        t.pending += sign * int(p.bid is not None and not p.restored)
        if not t.count:
            del self.tiers[p.tier]

    def exposure(self):
        """Gross debt below trigger, including pending and protected lots."""
        return sum((t.debt for a, t in self.tiers.items()
                    if a > self.reference_tick), F(0))

    def open(self, owner, collateral, debt):
        c, d = number(collateral), number(debt)
        w = self.wallets[owner]
        require(0 < c <= w.mina and d > 0, "invalid deposit or debt")
        require(c * self.reference >= self.target * d, "insufficient collateral")
        w.mina -= c
        w.usd += d
        self.serial += 1
        p = Position(owner, c, d, self._tier(c, d))
        self.positions[self.serial] = p
        self._track(p, 1)
        return self.serial

    def _refund(self, p):
        if p.bid:
            self.wallets[p.bid.buyer].usd += p.bid.escrow
            p.bid = None
        p.restored = False

    def improve(self, pid, owner, repay=0, deposit=0):
        """A pending auction can be cancelled by curing at the reference price."""
        p = self.positions[pid]
        w = self.wallets[owner]
        r, c = number(repay), number(deposit)
        require(p.owner == owner and 0 <= r <= min(w.usd, p.debt)
                and 0 <= c <= w.mina and r + c > 0, "invalid adjustment")
        require(not p.bid or self.now < p.bid.deadline, "settle first")
        debt, collateral = p.debt - r, p.collateral + c
        tier = self._tier(collateral, debt) if debt else None
        if p.bid and debt:
            require(tier <= self.reference_tick, "must cure pending position")
        self._track(p, -1)
        self._refund(p)
        w.usd -= r
        w.mina -= c
        if not debt:
            w.mina += collateral
            del self.positions[pid]
        else:
            p.collateral, p.debt, p.tier = collateral, debt, tier
            self._track(p, 1)

    def bid(self, pid, buyer, price):
        p = self.positions[pid]
        price = number(price)
        w = self.wallets[buyer]
        require(not p.restored and buyer != p.owner, "protected or own position")
        if p.bid:
            require(self.now < p.bid.deadline and price > p.bid.price, "late or low bid")
            deadline = p.bid.deadline
        else:
            require(self.reference_tick < p.tier, "healthy position")
            require(price >= self.reference, "below reference")
            deadline = self.now + self.challenge_time
        cost = price * p.collateral
        credit = p.bid.escrow if p.bid and p.bid.buyer == buyer else 0
        require(w.usd + credit >= cost, "unfunded bid")
        self._track(p, -1)
        self._refund(p)
        w.usd -= cost
        p.bid = Bid(buyer, price, cost, deadline)
        self._track(p, 1)

    def settle(self, pid):
        """Permissionless. Returns a claim id only for a forced sale."""
        p = self.positions[pid]
        b = p.bid
        require(b and self.now >= b.deadline, "no due settlement")
        self._track(p, -1)
        if p.restored:
            self._refund(p)
            self._track(p, 1)
            return
        if self.tick(b.price) >= p.tier:
            p.restored = True
            b.deadline = self.now + self.quote_time
            self._track(p, 1)
            return
        if self.reference_tick >= p.tier:
            # A recovered feed can veto a stale low sale.
            self._refund(p)
            self._track(p, 1)
            return

        value = b.escrow
        paid = min(value, (self.target * p.debt - value) / (self.target - 1))
        sold = paid / b.price
        loss = max(F(0), p.debt - paid) if sold == p.collateral else F(0)
        covered = min(loss, self.reserve)
        self.reserve -= covered
        self.bad_debt += loss - covered
        self.wallets[b.buyer].usd += value - paid
        p.bid = None
        p.collateral -= sold
        p.debt -= paid + loss
        if p.debt:
            p.tier = self._tier(p.collateral, p.debt)
            self._track(p, 1)
        else:
            del self.positions[pid]
        self.serial += 1
        self.claims[self.serial] = Claim(p.owner, b.buyer, sold, paid, loss,
                                         self.now + self.claim_time)
        return self.serial

    def accept_quote(self, pid, owner):
        p = self.positions[pid]
        b = p.bid
        require(p.owner == owner and p.restored and self.now < b.deadline,
                "no executable quote")
        self._track(p, -1)
        self.wallets[owner].usd += b.escrow - p.debt
        self.wallets[b.buyer].mina += p.collateral
        del self.positions[pid]

    def trade(self, cid, seller, buyer, premium):
        """Simulate a mutually signed claim sale."""
        c = self.claims[cid]
        premium = number(premium)
        require(self.now < c.expiry and c.holder == seller, "inactive or wrong holder")
        require(0 <= premium <= self.wallets[buyer].usd, "invalid premium")
        self.wallets[buyer].usd -= premium
        self.wallets[seller].usd += premium
        c.holder = buyer

    def exercise(self, cid, holder):
        c = self.claims[cid]
        w = self.wallets[holder]
        require(self.now < c.expiry and c.holder == holder, "inactive or wrong holder")
        require(w.usd >= c.strike, "insufficient USD")
        w.usd -= c.strike
        self.wallets[c.buyer].usd += c.strike - c.shortfall
        retired = min(c.shortfall, self.bad_debt)
        self.bad_debt -= retired
        self.reserve += c.shortfall - retired
        w.mina += c.collateral
        del self.claims[cid]

    def expire(self, cid):
        c = self.claims[cid]
        require(self.now >= c.expiry, "still exercisable")
        self.wallets[c.buyer].mina += c.collateral
        del self.claims[cid]

    def check(self):
        """Reconstruct aggregates independently of incremental updates."""
        usd, mina, debt = self.reserve, F(0), F(0)
        assert min(self.reserve, self.bad_debt) >= 0
        for w in self.wallets.values():
            assert min(w.usd, w.mina) >= 0
            usd += w.usd
            mina += w.mina
        totals = defaultdict(Tier)
        for p in self.positions.values():
            assert min(p.debt, p.collateral) > 0
            assert p.tier == self._tier(p.collateral, p.debt)
            t = totals[p.tier]
            t.count += 1
            t.collateral += p.collateral
            t.debt += p.debt
            debt += p.debt
            mina += p.collateral
            assert not p.restored or p.bid
            if p.bid:
                assert p.bid.escrow == p.bid.price * p.collateral > 0
                usd += p.bid.escrow
                t.pending += int(not p.restored)
        assert totals == self.tiers
        for c in self.claims.values():
            assert min(c.collateral, c.paid) > 0 and c.shortfall >= 0
            mina += c.collateral
        assert mina == self.initial_mina
        assert usd == self.initial_usd + debt + self.bad_debt


def example(reserve=10):
    m = CDP(reserve=reserve)
    m.fund("owner", mina=150)
    m.fund("buyer", usd=100)
    m.fund("rescuer", usd=100)
    pid = m.open("owner", 100, 50)
    m.set_price(.20)
    m.bid(pid, "buyer", .20)
    m.check()
    return m, pid


def demo():
    for price in (.70, .60, .20):
        m, pid = example()
        if price > .20:
            m.bid(pid, "rescuer", price)
        m.advance(m.challenge_time)
        cid = m.settle(pid)
        m.check()
        print(f"\nReference $0.20, winning bid ${price:.2f}/MINA")
        if cid is None:
            print("Restored. Owner may sell for $70 or keep the CDP.")
            m.set_price(price)
            m.advance(m.quote_time)
            m.settle(pid)
        else:
            c = m.claims[cid]
            print(f"Sold {float(c.collateral):.2f} MINA for ${float(c.paid):.2f}"
                  f" | buyback strike ${float(c.strike):.2f}")
        if pid in m.positions:
            p = m.positions[pid]
            print(f"Remaining CDP: {float(p.collateral):.2f} MINA,"
                  f" ${float(p.debt):.2f} debt, tier {p.tier}")
        print(f"Reserve ${float(m.reserve):.2f} | uncovered debt ${float(m.bad_debt):.2f}")
        m.check()


class Tests(unittest.TestCase):
    def test_restore_and_release(self):
        m, pid = example()
        m.advance(3)
        m.bid(pid, "rescuer", .70)
        self.assertEqual(m.wallets["buyer"].usd, 100)
        self.assertEqual(m.wallets["rescuer"].usd, 30)
        for _ in range(10):
            m.set_price(.20)
        self.assertRaises(ValueError, m.settle, pid)
        m.advance()
        self.assertRaises(ValueError, m.bid, pid, "buyer", .80)
        m.settle(pid)
        m.check()
        p = m.positions[pid]
        self.assertEqual((p.collateral, p.debt, p.restored), (100, 50, True))
        m.advance(m.quote_time)
        self.assertRaises(ValueError, m.accept_quote, pid, "owner")
        m.settle(pid)
        self.assertEqual(m.wallets["rescuer"].usd, 100)
        self.assertFalse(p.restored)
        m.check()

    def test_binding_quote(self):
        m, pid = example()
        m.bid(pid, "rescuer", .70)
        m.advance(4)
        m.settle(pid)
        m.accept_quote(pid, "owner")
        self.assertEqual(m.wallets["rescuer"].mina, 100)
        self.assertEqual(m.wallets["owner"].usd, 70)
        m.check()

    def test_partial(self):
        m, pid = example()
        m.bid(pid, "buyer", .60)
        m.advance(4)
        cid = m.settle(pid)
        p = m.positions[pid]
        self.assertEqual((p.collateral, p.debt), (50, 20))
        self.assertEqual(m.wallets["buyer"].usd, 70)
        self.assertEqual(m.claims[cid].paid, 30)
        m.check()
        m.advance(8)
        self.assertRaises(ValueError, m.exercise, cid, "owner")
        m.expire(cid)
        self.assertEqual(m.wallets["buyer"].mina, 50)
        m.check()

    def test_loss_and_recovery(self):
        m, pid = example()
        m.advance(4)
        cid = m.settle(pid)
        self.assertEqual((m.reserve, m.bad_debt), (0, 20))
        self.assertEqual(m.claims[cid].strike, 51)
        m.check()
        m.trade(cid, "owner", "rescuer", 9)
        self.assertRaises(ValueError, m.exercise, cid, "owner")
        m.exercise(cid, "rescuer")
        self.assertEqual((m.reserve, m.bad_debt), (10, 0))
        self.assertEqual(m.wallets["rescuer"].mina, 100)
        self.assertEqual(m.wallets["buyer"].usd, 101)
        m.check()

    def test_cure(self):
        m, pid = example()
        self.assertRaises(ValueError, m.improve, pid, "owner", repay=1)
        m.improve(pid, "owner", repay=30, deposit=50)
        self.assertEqual(m.exposure(), 0)
        self.assertEqual(m.wallets["buyer"].usd, 100)
        m.improve(pid, "owner", repay=20)
        m.check()

    def test_recovered_reference(self):
        m, pid = example()
        m.set_price(1)
        m.advance(4)
        m.settle(pid)
        self.assertIsNone(m.positions[pid].bid)
        self.assertEqual(m.wallets["buyer"].usd, 100)
        m.check()

    def test_failed_bids_leave_escrow_intact(self):
        m, pid = example()
        for price in (.19, .20, 1.1):
            self.assertRaises(ValueError, m.bid, pid, "rescuer", price)
            m.check()
        self.assertEqual(m.positions[pid].bid.escrow, 20)

    def test_tiers(self):
        for a in (-100, -1, 0, 1, 100):
            self.assertEqual(CDP.tick(CDP.step ** a), a)
            self.assertEqual(CDP.tick(CDP.step ** a * F(99999, 100000)), a - 1)
        m, pid = example()
        m.set_price(1)
        m.open("owner", 50, 25)
        m.set_price(.20)
        self.assertEqual(m.exposure(), 75)
        self.assertEqual(m.tiers[m.positions[pid].tier].pending, 1)
        m.check()


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        unittest.main(argv=sys.argv[:1], verbosity=2)
    else:
        demo()
