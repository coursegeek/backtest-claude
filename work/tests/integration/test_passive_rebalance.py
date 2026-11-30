"""The reported strategy over the full real-data window, with an independent passive path."""
import math

import pytest

from src.app import run_portfolio
from src.cli import resolve
from src.models import State, TradeReason


def passive_run(capital):
    cfg = resolve(["run", "--weights", "stocks=0.6,gold=0.2,btc=0.2",
                   "--start", "2013-01-01", "--end", "2026-07-31", "--as-of-date", "2026-11-30",
                   "--rebalance", "band", "--rebalance-band-pp", "1", "--sell-fraction", "0",
                   "--tax-profile", "none", "--initial-capital", str(capital)])
    return run_portfolio(cfg, write=False)


@pytest.fixture(scope="module")
def reference():
    return passive_run(1_000_000)


def test_zero_sell_fraction_matches_passive_strategy(reference):
    e = reference.engine
    weights = {"stocks": .6, "gold": .2, "btc": .2}
    capital = 1_000_000
    values = {a: capital * w for a, w in weights.items()}
    assert e.initial_ledger.components() == {**values, "rf_base": 0.,
                                             **{f"rf_reserve_{a}": 0. for a in weights}}
    assert {t.reason for t in e.trades} == {TradeReason.BAND_REBALANCE}
    assert not e.transfers and not e.payments
    assert all({w.effective_states[a] for w in e.weeks} == set(State) for a in weights)
    triggered = False
    for week in e.weeks:
        assert bool(week.rebalance) == triggered
        if triggered:
            nav = math.fsum(values.values())
            values = {a: nav * w for a, w in weights.items()}
        for a in weights:
            values[a] *= 1 + week.market.asset_returns[a]
            assert week.ledger_end.asset(a) == pytest.approx(values[a], rel=1e-13)
            assert week.ledger_end.reserve(a) == 0.
        nav = math.fsum(values.values())
        assert 0 <= week.ledger_end.rf_base < 1e-14 * nav
        triggered = any(abs(values[a] / nav - weights[a]) >= .01 for a in weights)


@pytest.mark.parametrize("capital", [10_000, 100_000_000, 1_000_000_000])
def test_capital_scale(reference, capital):
    run = passive_run(capital)
    # Fewer than 710 weekly multiplications and rebalances. 1e-13 relative covers
    # accumulated binary64 rounding while resolving changes far below a basis point.
    for key in ("cagr", "max_drawdown", "turnover"):
        assert getattr(run.metrics, key) == pytest.approx(getattr(reference.metrics, key), rel=1e-13)
    def triggers(result):
        return [(e.trigger_source_week, e.week_key) for e in result.engine.rebalance_events]
    assert triggers(run) == triggers(reference)
    for w, ref in zip(run.engine.weeks, reference.engine.weeks, strict=True):
        assert w.week_key == ref.week_key
        assert w.nav_end / capital == pytest.approx(ref.nav_end / 1e6, rel=1e-13)
        assert w.ledger_end.sleeve_weights() == pytest.approx(ref.ledger_end.sleeve_weights(),
                                                              abs=1e-14, rel=0.)
