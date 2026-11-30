"""Cash settlement at portfolio scale, with the balances observed before the 1 pp scan failed."""
import datetime as dt
import math

import pytest

from fixtures.builders import params_for
from src.costs import CostModel
from src.engine import AmountsDue, WeekContext, WeekMarket, WorkingPortfolio
from src.ledger import Ledger
from src.models import RISKY_ASSETS, State, TradeReason
from src.rebalancing import BoundaryRebalanceHooks, StrategicHooks, execute_rebalance

WEEK = dt.date(2017, 4, 7)
TARGETS = dict(stocks=.6, gold=.2, btc=.2, rf=0.)
REAL = Ledger(stocks=2654466.533496379, gold=904557.3064435836, btc=964864.1402822409)
SYNTHETIC = Ledger(stocks=79825793.42041852, gold=79826013.71001938, btc=39912676.4206084)
REASON = TradeReason.BAND_REBALANCE


def rebalance(ledger, *, costs=CostModel(), due=0., gold_off=False, boundary=False,
              targets=TARGETS):
    pf = WorkingPortfolio(ledger, costs, "FIFO", WEEK - dt.timedelta(days=7))
    states = dict.fromkeys(RISKY_ASSETS, State.RISK_ON)
    if gold_off:
        states["gold"] = State.RISK_OFF
    params = {a: params_for(a, sell_fraction=0.) for a in RISKY_ASSETS}
    ctx = WeekContext(WEEK, WEEK - dt.timedelta(days=7), 1, targets, params,
                      states.copy(), states.copy())
    if boundary:
        hook = BoundaryRebalanceHooks(StrategicHooks(), WEEK, force=True)
        hook.rebalance_or_fund(ctx, pf, AmountsDue(due))
    else:
        execute_rebalance(pf, ctx, AmountsDue(due), REASON, "band", ctx.prev_week, WEEK)
    event, = pf.rebalance_events
    assert ctx.effective_states == ctx.confirmed_states == states
    pf.ledger.check()
    pf.check_holdings()
    assert math.fsum(p.amount for p in pf.payments) == due
    expected = ledger.nav - due - event.transaction_costs - event.slippage
    assert abs(pf.ledger.nav - expected) <= 2 * math.ulp(ledger.nav)
    assert pf.ledger.sleeve_weights() == pytest.approx(targets, abs=1e-14, rel=0)
    return pf


@pytest.mark.parametrize("ledger,asset,cash,planned,off,boundary", [
    (SYNTHETIC, "btc", 220.2896008491516, 220.28960086405277, False, False),
    (REAL, "gold", 220.28960085683502, 220.28960085718427, True, False),
    (REAL, "gold", 220.28960085683502, 220.28960085718427, True, True),
])
def test_small_final_purchase(ledger, asset, cash, planned, off, boundary):
    assert TARGETS[asset] * ledger.nav - ledger.asset(asset) == planned
    assert planned > cash * (1 + 1e-12) + 1e-12  # original exception
    pf = rebalance(ledger, gold_off=off, boundary=boundary)
    trade = pf.trades[-1]
    assert trade.asset == asset
    assert trade.reason == (TradeReason.WALK_FORWARD_REBALANCE if boundary else REASON)
    assert trade.reserve_before == trade.gross_traded_value == -trade.net_cash_flow == cash
    assert trade.units == trade.cost_basis == cash
    assert trade.reserve_after == pf.ledger.rf_base == 0
    assert pf.book.lots(asset)[-1].units == cash
    assert pf.book.lots(asset)[-1].cost == cash


def test_costs_and_due_use_actual_cash():
    pf = rebalance(REAL, costs=CostModel(10, 5), due=100., gold_off=True)
    sale, first, last = pf.trades
    cash = sale.net_cash_flow - 100. + first.net_cash_flow
    assert cash == 164.5345078002283
    assert last.reserve_before == -last.net_cash_flow == last.cost_basis == cash
    gross = cash / (1 + 0.001 + 0.0005)
    assert last.gross_traded_value == last.units == gross
    assert (last.transaction_cost, last.slippage) == (gross * 0.001, gross * 0.0005)
    assert abs(math.fsum((gross, last.transaction_cost, last.slippage)) - cash) <= math.ulp(cash)
    assert pf.book.lots("gold")[-1].cost == cash
    assert pf.book.lots("gold")[-1].units == gross
    assert last.reserve_after == 0


@pytest.mark.parametrize("method", ["buy", "buy_with_cash"])
def test_cash_local_tolerance_cannot_create_units(method):
    costs = CostModel(10, 5)
    pf = WorkingPortfolio(Ledger(stocks=1e9, rf_base=100.), costs, "FIFO", WEEK)
    pf.apply_returns(WeekMarket(WEEK, {"stocks": 0., "gold": 1.}, 0.))
    amount = 100. + 5e-11
    if method == "buy":
        amount /= 1 + costs.tc_rate + costs.slip_rate
    trade = getattr(pf, method)(WEEK, "gold", amount, REASON, "rf_base")
    assert trade.units * 2 == trade.gross_traded_value == 100. / (1 + .001 + .0005)
    assert trade.cost_basis == -trade.net_cash_flow == 100.
    assert pf.book.lots("gold")[-1].units == trade.units
    assert pf.ledger.gold == trade.gross_traded_value
    n = pf.snapshot(WEEK)
    assert getattr(pf, method)(WEEK, "gold", 1e-13, REASON, "rf_base") is None
    assert n == pf.snapshot(WEEK) and pf.trades == [trade]
    with pytest.raises(ValueError, match="cannot spend"):
        getattr(pf, method)(WEEK, "gold", .01, REASON, "rf_base")
    assert n == pf.snapshot(WEEK) and pf.trades == [trade]


def test_underfunded_rebalance_is_rejected():
    # About 0.0001 PLN: below the 0.001 PLN dust threshold yet hundreds of NAV ulps.
    with pytest.raises(ValueError, match="cannot spend"):
        rebalance(Ledger(rf_base=1e9), targets={**TARGETS, "btc": .2000000000001})


def test_materially_underfunded_reserve_is_rejected():
    # Gold's sleeve is entirely in its reserve. The excess target would otherwise be
    # silently truncated by the last RF transfer.
    ledger = Ledger(rf_base=1e9-1, rf_reserve_gold=1.)
    with pytest.raises(ValueError, match="cannot fund reserve"):
        rebalance(ledger, targets={**TARGETS, "gold": .2000000005}, gold_off=True)


@pytest.mark.parametrize("reserve", [False, True])
def test_sub_dust_inflow_needed_by_a_buy(reserve):
    small = .00005
    ledger = Ledger(stocks=6e7-1000, gold=2e7+1000-small, btc=2e7)
    if reserve:
        ledger = ledger.replace(rf_reserve_btc=small)
    else:
        ledger = ledger.replace(btc=ledger.btc+small)
    pf = rebalance(ledger)
    purchase = pf.trades[-1]
    assert abs(purchase.gross_traded_value - 1000.) <= math.ulp(ledger.nav)
    assert purchase.gross_traded_value == -purchase.net_cash_flow <= purchase.reserve_before
    if reserve:
        assert [t.amount for t in pf.transfers] == [small]
    else:
        assert 0 < pf.trades[1].gross_traded_value < .0001


@pytest.mark.parametrize("due", [.00006, 1.000000003])
def test_due_smaller_than_dust_or_underfunded_by_rounding(due):
    pf = rebalance(Ledger(stocks=1e8), targets=dict(stocks=1., gold=0., btc=0., rf=0.), due=due)
    assert all(t.asset == "stocks" and t.side == "sell" for t in pf.trades)
    assert math.fsum(t.net_cash_flow for t in pf.trades) >= due


def test_transfer_to_self_cannot_create_capital():
    pf = WorkingPortfolio(Ledger(rf_base=100.), CostModel(), "FIFO", WEEK)
    with pytest.raises(ValueError, match="different components"):
        pf.transfer(WEEK, "rf_base", "rf_base", 10., "rebalance")
    assert pf.ledger.nav == 100. and not pf.transfers
