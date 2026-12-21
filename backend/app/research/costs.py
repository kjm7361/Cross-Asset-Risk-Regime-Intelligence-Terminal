"""Proportional overlays on the registered, capital-independent gross portfolios."""
from __future__ import annotations

from datetime import date
from hashlib import sha256
from math import fsum, isclose, isfinite, sqrt
from pathlib import Path
from typing import Literal, TYPE_CHECKING

import numpy as np
from pydantic import FiniteFloat, StrictInt, field_validator

from .schemas import Frozen, Digest

if TYPE_CHECKING:
    from .walkforward import Result

RATES = (0, 5, 10, 25, 50)
VERSION = sha256(Path(__file__).read_bytes()).hexdigest()


def turnover(before: dict[str, float], target: dict[str, float]) -> float:
    for weights in (before, target):
        if (any(not isfinite(v) or v < 0 or v > 1 for v in weights.values())
                or abs(fsum(weights.values()) - 1) > 1e-10):
            raise ValueError("expected fully funded long-only allocation")
    assets = sorted(before.keys() | target.keys())
    return min(1., fsum(abs(target.get(a, 0) - before.get(a, 0)) for a in assets) / 2)


class Proportional(Frozen):
    model: Literal["proportional"] = "proportional"
    bps: StrictInt = 10

    @field_validator("bps")
    @classmethod
    def registered(cls, value):
        if value not in RATES:
            raise ValueError("unregistered cost")
        return value

    def charge(self, wealth: float, turnover: float) -> float:
        if not isfinite(wealth) or wealth <= 0 or not 0 <= turnover <= 1:
            raise ValueError("invalid execution")
        fee = wealth * (self.bps / 10000 * turnover)
        if wealth <= fee:
            raise ValueError("insufficient investable wealth")
        return fee


class Settlement(Frozen):
    # Foreign key into the parent decision and execution ledgers.
    signal: date
    actual: date
    delay_sessions: int
    before: FiniteFloat
    after: FiniteFloat
    turnover: FiniteFloat
    rate: FiniteFloat
    fee: FiniteFloat
    paid: FiniteFloat
    weight_changes: dict[str, FiniteFloat]
    notional_changes: dict[str, FiniteFloat]
    purchases: FiniteFloat
    sales: FiniteFloat
    fallback: str | None
    solver: str | None


class Balance(Frozen):
    day: date
    nav: FiniteFloat | None
    net_return: FiniteFloat | None
    gap_return: FiniteFloat | None
    gross_cumulative: FiniteFloat | None
    net_cumulative: FiniteFloat | None
    fee: FiniteFloat
    paid: FiniteFloat
    turnover: FiniteFloat
    cumulative_turnover: FiniteFloat


class Metrics(Frozen):
    nav: FiniteFloat | None
    cumulative: FiniteFloat | None
    annual_mean: FiniteFloat | None
    cagr: FiniteFloat | None
    volatility: FiniteFloat | None
    sharpe: FiniteFloat | None
    drawdown: FiniteFloat


class Scenario(Frozen):
    policy: Proportional
    configuration_hash: Digest
    accounting_version: Digest = VERSION
    balances: tuple[Balance, ...]
    settlements: tuple[Settlement, ...]
    gross: Metrics
    net: Metrics
    initial: FiniteFloat
    gains: FiniteFloat
    paid: FiniteFloat
    drag: FiniteFloat
    terminal_difference: FiniteFloat | None
    turnover: FiniteFloat
    average_turnover: FiniteFloat | None
    fills: int
    scheduled_signals: int
    failed: int
    delayed: int
    cancelled: int
    missing: int
    fallback_rate: FiniteFloat | None
    constraint_violations: int
    coverage: FiniteFloat | None


def metrics(initial, values, daily):
    observed = np.array([initial] + [v for v in values if v is not None])
    final = values[-1]
    mean = float(np.mean(daily))*252 if daily else None
    vol = float(np.std(daily, ddof=1))*sqrt(252) if len(daily)>1 else None
    return Metrics(nav=final, cumulative=final/initial-1 if final else None,
                   annual_mean=mean, volatility=vol, sharpe=mean/vol if vol else None,
                   cagr=(final/initial)**(252/(len(values)-1))-1 if final and len(values)>1 else None,
                   drawdown=float(np.min(observed/np.maximum.accumulate(observed)-1)))


def settle(order, proposal, wealth, policy, paid):
    amount = turnover(order.pretrade, order.target)
    if (order.turnover is None or abs(amount-order.turnover)>1e-12
            or proposal.weights != order.target or order.target.get("CASH", 0)):
        raise ValueError("order does not match frozen target or drift")
    fee = policy.charge(wealth, amount)
    after = wealth-fee
    names = sorted(order.target.keys() | order.pretrade.keys())
    changes = {a: order.target.get(a,0)-order.pretrade.get(a,0) for a in names}
    dollars = {a: after*order.target.get(a,0)-wealth*order.pretrade.get(a,0) for a in names}
    if abs(fsum(dollars.values())+fee)>wealth*3e-10:
        raise ArithmeticError("unbalanced settlement")
    assets = [v for a,v in dollars.items() if a != "CASH"]
    record = proposal.calibration or proposal.conditional
    return Settlement(signal=order.signal, actual=order.actual, delay_sessions=len(order.delayed),
                      before=wealth, after=after, turnover=amount, rate=policy.charge(1,amount),
                      fee=fee, paid=paid+fee, weight_changes=changes, notional_changes=dollars,
                      purchases=fsum(max(v,0) for v in assets), sales=fsum(max(-v,0) for v in assets),
                      fallback=proposal.fallback, solver=record.status if record else None)


def account(result: Result, policy: Proportional) -> Scenario:
    """Scale gross units only at fills. The initial funding debit has no prior daily interval."""
    orders = {}
    signals = set()
    decisions = {d.close.date(): d for d in result.decisions}
    for order in result.executions:
        if order.signal in signals:
            raise ValueError("duplicate signal")
        signals.add(order.signal)
        if order.status == "filled":
            if (not order.actual or order.actual in orders or
                    not order.signal < order.requested <= order.actual < result.marks[-1].day):
                raise ValueError("invalid fill date")
            orders[order.actual] = order
    balances, settlements, gross, gross_daily, net_daily = [], [], [], [], []
    initial = previous = result.config.wealth
    scale = 1.
    paid = total = gains = 0.
    for m in result.marks:
        if balances and m.day <= balances[-1].day:
            raise ValueError("unordered marks")
        order = orders.pop(m.day, None)
        value = m.state.nav if m.state else None
        gross.append(value)
        fee = amount = 0.
        nav = daily = gap = None
        if value is not None:
            if value <= 0 or not isfinite(value):
                raise ValueError("invalid mark")
            nav = value*scale
            gains += nav-previous
            if order:
                fill = settle(order, decisions[order.signal].target, nav, policy, paid)
                settlements.append(fill)
                nav, fee, paid, amount = fill.after, fill.fee, fill.paid, fill.turnover
                total += amount
                scale *= 1-fill.rate
            if m.gross_return is not None:
                daily = nav/previous-1
                if m.eligible_for_inference:
                    gross_daily.append(m.gross_return)
                    net_daily.append(daily)
            elif m.gap_return is not None:
                gap = nav/previous-1
            if not isclose(nav/value, scale, rel_tol=1e-12):
                raise ArithmeticError("cost factor mismatch")
            previous = nav
        elif order:
            raise ValueError("unmarked execution")
        balances.append(Balance(day=m.day, nav=nav, net_return=daily, gap_return=gap,
            gross_cumulative=value/initial-1 if value else None, net_cumulative=nav/initial-1 if nav else None,
            fee=fee, paid=paid, turnover=amount, cumulative_turnover=total))
    if orders or not isclose(initial+gains-paid,previous,rel_tol=1e-10,abs_tol=initial*1e-12):
        raise ArithmeticError("unreconciled wealth or fills")
    active = [d for day,d in decisions.items() if day < balances[-1].day]
    cap = 1 if result.provenance["strategy"]=="EB" else result.config.max_weight
    key = sha256((result.configuration_hash+VERSION+policy.model_dump_json()).encode()).hexdigest()
    return Scenario(policy=policy, configuration_hash=key, balances=balances, settlements=settlements,
        initial=initial, gross=metrics(initial,gross,gross_daily),
        net=metrics(initial,[b.nav for b in balances],net_daily),
        gains=gains, paid=paid, drag=1-scale, terminal_difference=gross[-1]-previous if gross[-1] else None,
        turnover=total, average_turnover=total/len(settlements) if settlements else None,
        fills=len(settlements), scheduled_signals=len(active), failed=sum(bool(d.failure) for d in active),
        delayed=sum(bool(o.delayed) for o in result.executions),
        cancelled=sum(o.status!="filled" for o in result.executions), missing=gross.count(None),
        fallback_rate=sum(bool(d.target and d.target.fallback) for d in active)/len(active) if active else None,
        constraint_violations=sum(max(o.target.values())>cap+1e-12 for o in result.executions),
        coverage=result.coverage)


def sensitivity(result: Result, rates=RATES) -> Result:
    scenarios = tuple(account(result, Proportional(bps=k)) for k in rates)
    return result.model_copy(update={"scenarios": scenarios})
