"""Strategic rebalancing and sell_to_pay (REB-001, REB-006..009, TAX-006, TAX-007, PORT-011
step 3, Q-017, Q-039, Q-046).

Separated into
  * trigger detection  - calendar_trigger(), band_deviation()
  * planning           - plan_rebalance(): cost-aware, exact, key-order independent
  * execution          - execute_rebalance(), sell_to_pay()
and wired into the central engine through ``StrategicHooks`` (steps 3 and 6); without a
trigger, positive amounts due are funded by ``sell_to_pay`` (src/sell_to_pay.py, TAX-006).

Rebalance planning (TAX-007, TEST-054). With NAV0 = NAV after signal trades, D = amounts due,
c = transaction cost rate + slippage rate, strategic targets w_a (a in stocks, gold, btc) and
w_rf, and the asset share s_a of each sleeve (1 for RISK_ON, current asset/sleeve for RISK_OFF,
REB-009), the final NAV F solves

    F + c * sum_a |s_a w_a F - A_a| = NAV0 - D

(asset trades cost c per unit traded; RF transfers are free). The left side is strictly
increasing and piecewise linear in F, so F is found exactly on the segment between sorted
breakpoints A_a/(s_a w_a). Targets are then asset_a = s_a w_a F, reserve_a = (1-s_a) w_a F,
rf_base = w_rf F. Sums use math.fsum, which is exactly rounded and therefore independent of
the order of the assets.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from typing import Optional

from .calendar import WEEK, is_first_week_of_period
from .costs import CostModel
from .engine import AmountsDue, PipelineHooks, WeekContext
from .errors import ConfigError, InsolvencyError
from .allocation import risk_off_asset_share
from .models import RISKY_ASSETS, RebalanceEvent, State, TradeReason, canonical_assets
from .rf import RF_BASE, reserve_name
from .sell_to_pay import DueCursor, sell_to_pay

MODES = ("signal-only", "weekly", "monthly", "quarterly", "annually", "band")
ALIASES = {"yearly": "annually"}
CALENDAR_MODES = ("weekly", "monthly", "quarterly", "annually")
BAND_TOL = 1e-12
DUST_REL = 1e-12


def normalize_mode(mode: str) -> str:
    mode = ALIASES.get(mode, mode)
    if mode not in MODES:
        raise ConfigError(f"portfolio.rebalance: {mode!r} not in {MODES} (or 'yearly')")
    return mode


# ============================================================================ triggers
def calendar_trigger(mode: str, prev_week: Optional[dt.date], week: dt.date) -> bool:
    """REB-006/Q-039: first retained record whose Friday week_key is in a new period relative
    to the previous retained record; the first record (initial allocation) never triggers."""
    if mode not in CALENDAR_MODES or prev_week is None:
        return False
    return is_first_week_of_period(prev_week, week, mode)


def band_deviation(ledger, targets: dict) -> tuple:
    """REB-007: largest |actual sleeve weight - target| over all strategic sleeves
    (stocks, gold, btc sleeves incl. reserves, and rf_base). Returns (max_dev, per_sleeve)."""
    w = ledger.sleeve_weights()
    devs = {s: abs(w[s] - targets[s]) for s in sorted(w)}
    return max(devs.values()), devs


def band_breached(ledger, targets: dict, band_pp: float) -> tuple:
    """Deviation in percentage points: band_pp=1 means 0.01 absolute weight, not 1% relative."""
    m, devs = band_deviation(ledger, targets)
    return m >= band_pp / 100.0 - BAND_TOL, m


# ============================================================================ planning
@dataclass(frozen=True)
class RebalancePlan:
    nav_after_signal: float
    amounts_due: float
    cost_rate: float
    final_nav: float
    asset_share: dict            # a -> s_a
    target_asset: dict           # a -> s_a w_a F
    target_reserve: dict         # a -> (1-s_a) w_a F
    target_rf_base: float
    deltas: dict                 # a -> target_asset - current asset (+ buy, - sell)


def asset_shares(ledger, effective_states: dict, params: dict) -> dict:
    """REB-009: RISK_ON sleeves stay 100% in the asset; RISK_OFF sleeves keep their current
    asset/reserve split (or the initial risk-off split when the sleeve is empty)."""
    out = {}
    for a in RISKY_ASSETS:
        state = effective_states.get(a, State.RISK_ON)
        if state == State.RISK_ON:
            out[a] = 1.0
        else:
            total = ledger.sleeve(a)
            out[a] = ledger.asset(a) / total if total > 0 else 1.0 - params[a].sell_fraction
    return out


def solve_final_nav(assets: dict, k: dict, available: float, c: float) -> float:
    """Solve F + c*sum|k_a F - A_a| = available for F >= 0 (unique; exact on its segment)."""
    def g(f):
        return f + c * math.fsum(abs(k[a] * f - assets[a]) for a in assets) - available

    if c == 0.0:
        f = available
    else:
        if g(0.0) > 0:
            return -1.0                                   # insolvent: caller raises
        bps = sorted({assets[a] / k[a] for a in assets if k[a] > 0 and assets[a] > 0})
        lo = 0.0
        for bp in bps:
            if g(bp) >= 0:
                hi = bp
                break
            lo = bp
        else:
            hi = None
        probe = lo + 1.0 if hi is None else (lo + hi) / 2.0
        slope = 1.0 + c * math.fsum((k[a] if k[a] * probe > assets[a] else -k[a]) for a in assets)
        f = lo - g(lo) / slope
    return f


def plan_rebalance(ledger, targets: dict, due: float, costs: CostModel, shares: dict,
                   week=None) -> RebalancePlan:
    nav0 = ledger.nav
    c = costs.tc_rate + costs.slip_rate
    A = {a: ledger.asset(a) for a in RISKY_ASSETS}
    k = {a: shares[a] * targets[a] for a in RISKY_ASSETS}
    available = nav0 - due
    f = solve_final_nav(A, k, available, c)
    if f < 0:
        net_liquidation = nav0 - c * math.fsum(A.values())
        raise InsolvencyError(week, due, net_liquidation)
    t_asset = {a: k[a] * f for a in RISKY_ASSETS}
    t_res = {a: (targets[a] - k[a]) * f for a in RISKY_ASSETS}
    deltas = {a: t_asset[a] - A[a] for a in RISKY_ASSETS}
    return RebalancePlan(nav0, due, c, f, dict(shares), t_asset, t_res, targets["rf"] * f, deltas)


# ============================================================================ execution
def allocation_shares(effective_states: dict, params: dict) -> dict:
    """Initial-allocation semantics of the sleeve split (SIG-018): RISK_ON -> 100% asset,
    RISK_OFF -> asset share 1 - sell_fraction (risk_off_asset_share); used by the walk-forward
    boundary rebalance so that the new selection's effective state defines the split (Q-022)."""
    out = {}
    for a in RISKY_ASSETS:
        if effective_states.get(a, State.RISK_ON) == State.RISK_OFF:
            out[a] = risk_off_asset_share(params[a])
        else:
            out[a] = 1.0
    return out


def _funding_dust(plan, before, releases, costs, dust, roundoff):
    """Keep sub-dust inflows when skipping them would underfund a payment or a buy."""
    if not (any(-dust <= d < 0 for d in plan.deltas.values())
            or any(0 < r <= dust for r in releases.values())):
        return dust
    cash = math.fsum([before.rf_base] +
                     [costs.sale(-d)[2] for d in plan.deltas.values() if d < -dust] +
                     [r for r in releases.values() if r > dust])
    buys = math.fsum(d * (1.0 + costs.tc_rate + costs.slip_rate)
                     for d in plan.deltas.values() if d > dust)
    top_ups = math.fsum(-r for r in releases.values() if r < -dust)
    if cash < plan.amounts_due or cash + roundoff < plan.amounts_due + buys + top_ups:
        return 0.0
    return dust


def _fund_payment_roundoff(pf, week, due, roundoff, reason):
    """A rounded target delta can raise slightly less than the liability. Actually fund it."""
    gap = due - pf.ledger.rf_base
    if not 0 < gap <= roundoff:
        return
    for a in RISKY_ASSETS:
        reserve = pf.ledger.reserve(a)
        if reserve > 0:
            pf.transfer(week, reserve_name(a), RF_BASE, min(gap, reserve),
                        f"{reason.value}_reserve_release")
            gap = due - pf.ledger.rf_base
            if gap <= 0:
                return
    net_per_unit = pf.costs.sale(1.0)[2]
    if net_per_unit > 0:
        # Prefer one sale. Canonical asset order breaks ties.
        for a in sorted(RISKY_ASSETS, key=pf.ledger.asset, reverse=True):
            gross = min(gap / net_per_unit, pf.ledger.asset(a))
            if gross > 0:
                pf.sell(week, a, gross, reason, RF_BASE, step=3)
                gap = due - pf.ledger.rf_base
                if gap <= 0:
                    return


def execute_rebalance(pf, ctx: WeekContext, due: AmountsDue, reason: TradeReason, mode: str,
                      source_week, nominal_week, max_dev=None, shares: Optional[dict] = None
                      ) -> RebalanceEvent:
    """TAX-007 order: plan -> sells -> (reserve releases) -> pay amounts due -> buys
    (-> reserve top-ups). Trades settle against rf_base; RF moves are cost-free transfers.
    ``shares`` overrides the REB-009 asset shares (walk-forward boundary)."""
    week = ctx.week
    before = pf.ledger
    if shares is None:
        shares = asset_shares(before, ctx.effective_states, ctx.params)
    plan = plan_rebalance(before, ctx.targets, due.total, pf.costs, shares, week)
    dust = DUST_REL * max(1.0, plan.nav_after_signal)
    # Target products, deltas and settlement of three asset legs round at portfolio scale.
    # Eight binary64 spacings allow for the solve and these operations, well below dust.
    roundoff = 8 * math.ulp(plan.nav_after_signal)
    n_trades = len(pf.trades)
    assets = canonical_assets(RISKY_ASSETS)
    releases = {a: before.reserve(a) - plan.target_reserve[a] for a in assets}
    funding_dust = _funding_dust(plan, before, releases, pf.costs, dust, roundoff)
    # 3b: sells and reserve releases
    for a in assets:
        if plan.deltas[a] < -funding_dust:
            pf.sell(week, a, -plan.deltas[a], reason, RF_BASE, step=3)
    for a in assets:
        release = releases[a]
        if release > funding_dust:
            pf.transfer(week, reserve_name(a), RF_BASE, release, f"{reason.value}_reserve_release")
    # 3c: amounts due from the proceeds
    _fund_payment_roundoff(pf, week, due.total, roundoff, reason)
    DueCursor(pf, week, due).pay(RF_BASE, due.total, "strategic_rebalance")
    # 3d: buys and reserve top-ups
    for a in assets:
        if plan.deltas[a] > dust:
            pf.buy(week, a, plan.deltas[a], reason, RF_BASE, step=3, cash_roundoff=roundoff)
    for a in assets:
        top_up = plan.target_reserve[a] - pf.ledger.reserve(a)
        if top_up > dust:
            cash = pf.ledger.rf_base
            if top_up > cash + roundoff:
                raise ValueError(f"{RF_BASE} holds {cash!r}, cannot fund reserve {top_up!r}")
            pf.transfer(week, RF_BASE, reserve_name(a), min(top_up, cash), f"{reason.value}_reserve_top_up")
    trades = pf.trades[n_trades:]
    after = pf.ledger
    event = RebalanceEvent(
        week, mode, reason, source_week, nominal_week, plan.nav_after_signal, due.total,
        plan.nav_after_signal - due.total, plan.final_nav, after.nav,
        math.fsum(t.transaction_cost for t in trades), math.fsum(t.slippage for t in trades),
        before.sleeve_weights(), after.sleeve_weights(), max_dev)
    pf.rebalance_events.append(event)
    return event


class StrategicHooks(PipelineHooks):
    """Step 3: strategic rebalance (calendar or band trigger) or, without a trigger,
    sell_to_pay for positive amounts due. Step 6: band trigger detection."""

    def __init__(self, mode: str = "signal-only", band_pp: Optional[float] = None,
                 pending: Optional[tuple] = None):
        self.mode = normalize_mode(mode)
        if self.mode == "band" and not (band_pp and band_pp > 0):
            raise ConfigError("band rebalancing requires portfolio.rebalance_band_pp > 0")
        self.band_pp = band_pp
        self.pending = pending        # (source_week, nominal_week, max_dev); carried by walk-forward

    def rebalance_or_fund(self, ctx: WeekContext, portfolio, due: AmountsDue) -> None:
        if calendar_trigger(self.mode, ctx.prev_week, ctx.week):
            execute_rebalance(portfolio, ctx, due, TradeReason.CALENDAR_REBALANCE, self.mode,
                              ctx.week, ctx.week)
        elif self.pending is not None:
            source, nominal, dev = self.pending
            self.pending = None
            execute_rebalance(portfolio, ctx, due, TradeReason.BAND_REBALANCE, self.mode,
                              source, nominal, dev)
        elif due.total > 0:
            sell_to_pay(portfolio, ctx, due)

    def end_of_week(self, ctx: WeekContext, portfolio) -> None:
        if self.mode != "band":
            return
        breached, dev = band_breached(portfolio.ledger, ctx.targets, self.band_pp)
        if breached:
            self.pending = (ctx.week, ctx.week + WEEK, dev)


class BoundaryRebalanceHooks(PipelineHooks):
    """Walk-forward boundary (Q-022, WF-013): in the first week of a new OOS segment, when the
    boundary requires it, step 3 is one cost-aware ``walk_forward_rebalance`` to the new
    selection's targets with the initial-allocation split of the effective signal states, paying
    the week's amounts due from the same plan (TAX-007); every other week (and a boundary that
    needs no rebalance) is handled by the wrapped strategic policy."""

    def __init__(self, strategic: StrategicHooks, boundary_week: dt.date, force: bool):
        self.strategic = strategic
        self.boundary_week = boundary_week
        self.force = force
        self.event = None

    @property
    def pending(self):
        return self.strategic.pending

    def rebalance_or_fund(self, ctx: WeekContext, portfolio, due: AmountsDue) -> None:
        if self.force and ctx.week == self.boundary_week:
            self.force = False
            self.event = execute_rebalance(
                portfolio, ctx, due, TradeReason.WALK_FORWARD_REBALANCE, "walk_forward", ctx.week,
                ctx.week, shares=allocation_shares(ctx.effective_states, ctx.params))
        else:
            self.strategic.rebalance_or_fund(ctx, portfolio, due)

    def end_of_week(self, ctx: WeekContext, portfolio) -> None:
        self.strategic.end_of_week(ctx, portfolio)


def hooks_from_config(cfg, pending: Optional[tuple] = None) -> StrategicHooks:
    band = cfg.get("portfolio.rebalance_band_pp")
    return StrategicHooks(cfg.get("portfolio.rebalance"), float(band) if band is not None else None,
                          pending)
