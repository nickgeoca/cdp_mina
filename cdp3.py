
# DeepSeek V4.1 Flash 1214 attempt at improving it

"""cdp_ref.py -- chain-agnostic reference model for a futures-rescue CDP (v0).

Core idea
---------
A CDP where liquidation is a SALE at the observed price, not a seizure. The
buyer pays P0 = C * p for the collateral and receives it; the borrower receives
a repurchase claim (a call) with strike K = P0 * (1 + kappa), exercisable until
expiry. The claim transfers any oracle-error windfall back to the borrower and
caps the liquidator at the fee kappa.

Tranches
--------
Positions pick a tier `a` with trigger price q_a = p_base * f^a. A position is
liquidatable iff the oracle tick k < a. Liquidatable tiers are always a
contiguous suffix of the ladder, so no traversal is needed: status is derived
from one integer (k). Max debt at open is theta * C * q_a.

What this model checks
----------------------
- MINA conservation, USD accounting (supply + bad debt == genesis + debt).
- Claim coverage: every open claim's collateral is locked with its short.
- Only underwater positions can be liquidated.
- Manipulation demo: attacker P&L vs a standard "repay D, seize C" CDP.

Out of scope (see SPEC.md): interest, fees, governance, oracle source,
multi-collateral, EVM encoding (the spec notes the O(1) tick formulation).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

EPS = 1e-6


@dataclass(frozen=True)
class Params:
    f: float = 1.02          # tranche spacing (2%)
    p_base: float = 0.50     # trigger price of tier 0, USD per MINA
    theta: float = 0.75      # max debt as a fraction of collateral value at trigger
    kappa: float = 0.05      # rescue fee: claim strike = P0 * (1 + kappa)
    ttl: int = 8             # claim lifetime in oracle steps

    def q(self, tier: int) -> float:
        return self.p_base * (self.f ** tier)

    def tick(self, price: float) -> int:
        return math.floor(math.log(price / self.p_base) / math.log(self.f) + 1e-9)


@dataclass
class Position:
    id: int
    owner: str
    tier: int
    collateral: float
    debt: float
    open: bool = True
    liquidated: bool = False
    claim_id: Optional[int] = None


@dataclass
class Claim:
    id: int
    pos_id: int
    holder: str
    short: str
    collateral: float
    strike: float
    expiry: int
    open: bool = True
    exercised: bool = False


class Ledger:
    def __init__(self, params: Params):
        self.p = params
        self.agents: dict[str, dict[str, float]] = {}
        self.positions: dict[int, Position] = {}
        self.claims: dict[int, Claim] = {}
        self.time = 0
        self.price: Optional[float] = None
        self.tick: Optional[int] = None
        self.bad_debt = 0.0
        self._next_pos = 0
        self._next_claim = 0
        self._genesis_mina = 0.0
        self._genesis_usd = 0.0

    # ------------------------------------------------------------------ setup
    def add_agent(self, name: str, mina: float = 0.0, usd: float = 0.0) -> None:
        assert name not in self.agents
        self.agents[name] = {"mina": mina, "locked": 0.0, "usd": usd}
        self._genesis_mina += mina
        self._genesis_usd += usd

    # ------------------------------------------------------------- oracle/time
    def set_price(self, price: float) -> None:
        assert price > 0
        self.time += 1
        self.price = price
        self.tick = self.p.tick(price)
        self._expire_due()

    def _expire_due(self) -> None:
        for c in self.claims.values():
            if c.open and self.time > c.expiry:
                short = self.agents[c.short]
                short["locked"] -= c.collateral
                short["mina"] += c.collateral
                c.open = False

    # ---------------------------------------------------------------- actions
    def open(self, owner: str, tier: int, collateral: float, debt: float) -> int:
        assert collateral > 0 and debt > 0
        assert self.tick is not None and tier <= self.tick, "tier must not be underwater at open"
        assert debt <= self.p.theta * collateral * self.p.q(tier) + EPS, "debt exceeds tier limit"
        a = self.agents[owner]
        assert a["mina"] >= collateral
        a["mina"] -= collateral
        a["usd"] += debt
        pid = self._next_pos
        self._next_pos += 1
        self.positions[pid] = Position(pid, owner, tier, collateral, debt)
        return pid

    def liquidate(self, pos_id: int, buyer: str) -> int:
        pos = self.positions[pos_id]
        assert pos.open and not pos.liquidated and pos.claim_id is None
        assert self.tick is not None and self.tick < pos.tier, "position is not underwater"
        p0 = pos.collateral * self.price
        shortfall = max(0.0, pos.debt - p0)
        excess = max(0.0, p0 - pos.debt)

        b = self.agents[buyer]
        assert b["usd"] >= p0
        b["usd"] -= p0
        self.agents[pos.owner]["usd"] += excess
        self.bad_debt += shortfall

        cid = self._next_claim
        self._next_claim += 1
        self.claims[cid] = Claim(
            cid, pos_id, pos.owner, buyer, pos.collateral,
            strike=p0 * (1.0 + self.p.kappa),
            expiry=self.time + self.p.ttl,
        )
        pos.debt = 0.0
        pos.collateral = 0.0
        pos.liquidated = True
        pos.open = False
        pos.claim_id = cid
        b["locked"] += self.claims[cid].collateral
        return cid

    def sell_claim(self, claim_id: int, buyer: str, premium: float) -> None:
        c = self.claims[claim_id]
        assert c.open and not c.exercised and premium >= 0
        b = self.agents[buyer]
        assert b["usd"] >= premium
        b["usd"] -= premium
        self.agents[c.holder]["usd"] += premium
        c.holder = buyer

    def exercise(self, claim_id: int, payer: str) -> None:
        c = self.claims[claim_id]
        assert c.open and self.time <= c.expiry
        a = self.agents[payer]
        assert a["usd"] >= c.strike
        short = self.agents[c.short]
        assert short["locked"] >= c.collateral - EPS
        a["usd"] -= c.strike
        short["usd"] += c.strike
        short["locked"] -= c.collateral
        a["mina"] += c.collateral
        c.open = False
        c.exercised = True

    def repay(self, pos_id: int, payer: str, amount: float) -> None:
        pos = self.positions[pos_id]
        assert pos.open and not pos.liquidated and amount > 0
        assert amount <= pos.debt + EPS
        a = self.agents[payer]
        assert a["usd"] >= amount
        a["usd"] -= amount
        pos.debt -= amount
        if pos.debt <= EPS:
            pos.debt = 0.0
            self.agents[pos.owner]["mina"] += pos.collateral
            pos.collateral = 0.0
            pos.open = False

    # -------------------------------------------------------------- invariants
    def violations(self) -> list[str]:
        v: list[str] = []
        for name, a in self.agents.items():
            for k in ("mina", "locked", "usd"):
                if a[k] < -EPS:
                    v.append(f"{name}.{k}={a[k]:.6f} < 0")
        total_mina = sum(a["mina"] + a["locked"] for a in self.agents.values())
        total_mina += sum(p.collateral for p in self.positions.values())
        if abs(total_mina - self._genesis_mina) > 1e-4:
            v.append(f"MINA conservation: {total_mina:.6f} != {self._genesis_mina:.6f}")
        total_usd = sum(a["usd"] for a in self.agents.values())
        debt = sum(p.debt for p in self.positions.values())
        if abs(total_usd - (self._genesis_usd + debt + self.bad_debt)) > 1e-4:
            v.append(f"USD accounting: usd={total_usd:.6f} bad={self.bad_debt:.6f} "
                     f"genesis={self._genesis_usd:.6f} debt={debt:.6f}")
        for c in self.claims.values():
            if c.open and self.agents[c.short]["locked"] + 1e-6 < c.collateral:
                v.append(f"claim {c.id} undercollateralised: locked="
                         f"{self.agents[c.short]['locked']:.6f} < {c.collateral:.6f}")
        for pos in self.positions.values():
            if pos.debt < -EPS or pos.collateral < -EPS:
                v.append(f"position {pos.id} negative balance")
            if pos.liquidated and pos.collateral > EPS:
                v.append(f"liquidated position {pos.id} still holds collateral")
            if pos.open and pos.debt > EPS:
                limit = self.p.theta * pos.collateral * self.p.q(pos.tier)
                if pos.debt > limit + 1e-4:
                    v.append(f"position {pos.id} over tier limit: {pos.debt:.6f} > {limit:.6f}")
        return v

    def assert_ok(self) -> None:
        v = self.violations()
        assert not v, "; ".join(v)


# ------------------------------------------------------------------ utilities
def net_worth(lg: Ledger, name: str, p_true: float) -> float:
    a = lg.agents[name]
    nw = (a["mina"] + a["locked"]) * p_true + a["usd"]
    for pos in lg.positions.values():
        if pos.open and pos.owner == name:
            nw += pos.collateral * p_true - pos.debt
    return nw


def rescue_market(lg: Ledger, claim_id: int, p_true: float,
                  rescuer: str = "rescuer", haircut: float = 0.10) -> Optional[float]:
    """An honest rescuer bids the claim's intrinsic value minus a haircut, then exercises."""
    c = lg.claims[claim_id]
    intrinsic = max(c.collateral * p_true - c.strike, 0.0)
    if intrinsic <= 0:
        return None
    premium = intrinsic * (1.0 - haircut)
    if lg.agents[rescuer]["usd"] < premium + c.strike:
        return None
    lg.sell_claim(claim_id, rescuer, premium)
    lg.exercise(claim_id, rescuer)
    lg.assert_ok()
    return premium


def baseline_attack_pnl(collateral: float, debt: float, p_true: float) -> tuple[float, float]:
    """Standard CDP: liquidator repays D, seizes C. (attacker pnl, victim pnl)."""
    att = collateral * p_true - debt
    return att, -att


# ---------------------------------------------------------------------- demo
PARAMS = Params()


def scenario(crash_price: float, p_true: float = 0.80, rescue: bool = True,
             haircut: float = 0.10, label: str = "") -> dict:
    lg = Ledger(PARAMS)
    lg.add_agent("victim", mina=100.0, usd=0.0)
    lg.add_agent("attacker", mina=0.0, usd=500.0)
    lg.add_agent("rescuer", mina=0.0, usd=500.0)
    lg.set_price(0.80)
    tier = lg.tick
    C = 100.0
    D = PARAMS.theta * C * PARAMS.q(tier)
    pid = lg.open("victim", tier, C, D)
    lg.assert_ok()

    v0 = net_worth(lg, "victim", p_true)
    a0 = net_worth(lg, "attacker", p_true)

    lg.set_price(crash_price)
    cid = lg.liquidate(pid, "attacker")
    lg.assert_ok()

    premium = None
    if rescue:
        premium = rescue_market(lg, cid, p_true, haircut=haircut)
    else:
        for _ in range(PARAMS.ttl + 1):
            lg.set_price(crash_price)
        lg.assert_ok()

    out = {
        "label": label,
        "tier": tier,
        "q_tier": PARAMS.q(tier),
        "debt": D,
        "crash": crash_price,
        "claim_strike": lg.claims[cid].strike,
        "premium": premium,
        "claim_open": lg.claims[cid].open,
        "victim_pnl": net_worth(lg, "victim", p_true) - v0,
        "attacker_pnl": net_worth(lg, "attacker", p_true) - a0,
        "rescuer_pnl": (net_worth(lg, "rescuer", p_true) - 500.0) if rescue else None,
        "bad_debt": lg.bad_debt,
    }
    base_att, base_vic = baseline_attack_pnl(C, D, p_true)
    out["baseline_attacker_pnl"] = base_att
    out["baseline_victim_pnl"] = base_vic
    return out


def print_scenario(s: dict) -> None:
    print(f"\n[{s['label']}]")
    print(f"  setup: tier={s['tier']} q={s['q_tier']:.4f} debt={s['debt']:.4f} "
          f"crash={s['crash']:.2f}")
    print(f"  claim: strike={s['claim_strike']:.4f} premium={s['premium']} "
          f"open_after={s['claim_open']}")
    print(f"  mechanism: victim {s['victim_pnl']:+.4f}  attacker {s['attacker_pnl']:+.4f}  "
          f"rescuer {s['rescuer_pnl']} bad_debt={s['bad_debt']:.4f}")
    print(f"  baseline : victim {s['baseline_victim_pnl']:+.4f}  "
          f"attacker {s['baseline_attacker_pnl']:+.4f}")


def demo() -> None:
    print("=" * 78)
    print("FUTURES-RESCUE CDP -- reference demo  (true price 0.80, tier trigger 0.7884)")
    print("=" * 78)
    for crash, label in ((0.75, "mild crash, rescued"), (0.50, "deep crash, rescued")):
        print_scenario(scenario(crash, rescue=True, label=label))
    print_scenario(scenario(0.75, rescue=False, label="mild crash, claim expires (no rescue)"))
    print_scenario(scenario(0.50, rescue=False, label="deep crash, claim expires (no rescue)"))


# ---------------------------------------------------------------------- fuzz
def fuzz(seed: int = 7, steps: int = 3000) -> None:
    rng = random.Random(seed)
    lg = Ledger(PARAMS)
    names = [f"a{i}" for i in range(5)]
    for n in names:
        lg.add_agent(n, mina=500.0, usd=500.0)
    lg.set_price(0.80)

    counts = {"open": 0, "liquidate": 0, "sell": 0, "exercise": 0, "repay": 0,
              "expire": 0, "skip": 0}

    def liquidatable() -> list[Position]:
        return [p for p in lg.positions.values()
                if p.open and not p.liquidated and lg.tick < p.tier]

    def open_claims() -> list[Claim]:
        return [c for c in lg.claims.values() if c.open]

    for _ in range(steps):
        # random walk, clamped
        price = min(3.0, max(0.15, lg.price * math.exp(rng.gauss(0, 0.03))))
        before_open = len([c for c in lg.claims.values() if c.open])
        lg.set_price(price)
        after_open = len([c for c in lg.claims.values() if c.open])
        counts["expire"] += before_open - after_open
        assert not lg.violations(), lg.violations()

        for _ in range(rng.randint(0, 3)):
            op = rng.choice(["open", "open", "liquidate", "liquidate",
                             "sell", "exercise", "repay"])
            if op == "open":
                name = rng.choice(names)
                C = rng.uniform(1.0, 50.0)
                if lg.agents[name]["mina"] < C:
                    counts["skip"] += 1
                    continue
                tier = lg.tick - rng.randint(0, 8)
                D = rng.uniform(0.1, 1.0) * PARAMS.theta * C * PARAMS.q(tier)
                if D <= 0.01:
                    counts["skip"] += 1
                    continue
                lg.open(name, tier, C, D)
                counts["open"] += 1
            elif op == "liquidate":
                cands = liquidatable()
                if not cands:
                    counts["skip"] += 1
                    continue
                pos = rng.choice(cands)
                buyer = rng.choice(names)
                p0 = pos.collateral * lg.price
                if lg.agents[buyer]["usd"] < p0:
                    counts["skip"] += 1
                    continue
                lg.liquidate(pos.id, buyer)
                counts["liquidate"] += 1
            elif op in ("sell", "exercise"):
                cs = open_claims()
                if not cs:
                    counts["skip"] += 1
                    continue
                c = rng.choice(cs)
                intrinsic = max(c.collateral * lg.price - c.strike, 0.0)
                if intrinsic <= 0:
                    counts["skip"] += 1
                    continue
                buyer = rng.choice(names)
                premium = intrinsic * rng.uniform(0.4, 0.9)
                if lg.agents[buyer]["usd"] < premium + c.strike:
                    counts["skip"] += 1
                    continue
                lg.sell_claim(c.id, buyer, premium)
                lg.exercise(c.id, buyer)
                counts["sell"] += 1
                counts["exercise"] += 1
            elif op == "repay":
                cands = [p for p in lg.positions.values()
                         if p.open and not p.liquidated and p.debt > 0]
                if not cands:
                    counts["skip"] += 1
                    continue
                pos = rng.choice(cands)
                payer = rng.choice(names)
                amount = pos.debt * rng.uniform(0.2, 1.0)
                if lg.agents[payer]["usd"] < amount:
                    counts["skip"] += 1
                    continue
                lg.repay(pos.id, payer, amount)
                counts["repay"] += 1
            assert not lg.violations(), (op, lg.violations())

    lg.assert_ok()
    total_usd = sum(a["usd"] for a in lg.agents.values())
    print("\n" + "=" * 78)
    print(f"FUZZ  seed={seed} steps={steps}")
    print(f"  ops: {counts}")
    print(f"  invariant violations: 0")
    print(f"  final: price={lg.price:.4f} tick={lg.tick} usd_wallets={total_usd:.2f} "
          f"bad_debt={lg.bad_debt:.2f} "
          f"open_positions={sum(p.open for p in lg.positions.values())} "
          f"claims={len(lg.claims)} claim_open={sum(c.open for c in lg.claims.values())}")


if __name__ == "__main__":
    demo()
    fuzz()
