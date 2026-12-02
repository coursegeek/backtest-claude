"""Read-only evidence checks and small weekly-engine fixtures. Run from any directory."""
import csv
import hashlib
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work"))
from src.calendar import is_completed
from src.data_loader import load_stocks_signal
from src.engine import EngineInputs, WeekMarket, run_engine
from src.models import PricePoint, PriceSeries, SignalParams
from src.rebalancing import StrategicHooks

WEEK = timedelta(weeks=1)
CONFIRM = date(2026, 4, 10)
A10 = ROOT / "research/15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10"


def close(actual, expected):
    assert math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-12), (actual, expected)


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def series(asset, prices):
    points = []
    for offset, price in prices:
        key = CONFIRM + offset * WEEK
        availability = key + timedelta(days=2) if asset == "btc" else key
        points.append(PricePoint(key, price, availability, key - timedelta(days=4)))
    return PriceSeries(asset, tuple(points), None)


def params(asset, fraction, delay=1):
    return SignalParams(asset, 2, 0, 0, 1, 1, delay, fraction, "sell_fraction_current")


def fixture(side, *, asset="stocks", fraction=1, delay=1, returns=(0.,), rf=0.,
            offsets=None):
    # For reentry, establish an effective OFF state before the confirmation at offset 0.
    history = [(-3, 100), (-2, 80), (-1, 80), (0, 100)] if side == "buy" else [(-1, 110), (0, 100)]
    offsets = tuple(range(1, len(returns) + 1)) if offsets is None else offsets
    weeks = tuple(CONFIRM + i * WEEK for i in offsets)
    prices = history + [(i, 100) for i in range(1, max(offsets) + 1)]
    if asset == "btc":
        mark = history[-1][1]
        prices = history.copy()
        for i, ret in zip(offsets, returns, strict=True):
            mark *= 1 + ret
            prices.append((i, mark))
    market = {w: WeekMarket(w, {asset: r}, rf) for w, r in zip(weeks, returns, strict=True)}
    targets = dict(stocks=0., gold=0., btc=0., rf=0.)
    targets[asset] = 1.
    inputs = EngineInputs(weeks, market, {asset: series(asset, prices)}, {asset: params(asset, fraction, delay)},
                          targets, 100., run_start=CONFIRM + WEEK)
    return run_engine(inputs)


def show(label, actual, expected, reference):
    close(actual, expected)
    print(f"{label:18} {actual:12.6f} {reference:12.6f} {actual-reference:+12.6f}")


def synthetic():
    print("Fixture               Weekly    Reference   Weekly minus reference")
    # Open marks are analytical inputs only. The production API receives weekly returns.
    for label, side, asset, opening, end, fraction, rf in [
        ("A buy gap up", "buy", "stocks", 110, 115, 1, 0),
        ("B sell gap down", "sell", "stocks", 90, 85, 1, 0),
        ("C partial exit", "sell", "stocks", 110, 115, .3, .01),
        ("D Sunday BTC", "sell", "btc", 103, 95, 1, 0),
        ("F holiday buy", "buy", "stocks", 105, 108, 1, 0),
    ]:
        result = fixture(side, asset=asset, fraction=fraction, returns=(end/100-1,), rf=rf)
        trade, = result.trades
        assert trade.side == side and trade.confirm_week == CONFIRM and trade.pipeline_step == 1
        close(trade.gross_traded_value, 100*fraction)
        if side == "buy":
            expected, reference = end, 100*end/opening
        else:
            expected = (1-fraction)*end + fraction*100*(1+rf)
            reference = (1-fraction)*end + fraction*opening*(1+rf)
        show(label, result.final_ledger.nav, expected, reference)

    for delay in range(1, 5):
        result = fixture("sell", delay=delay, returns=(.02,)*4)
        trade, = result.trades
        assert trade.week_key == CONFIRM + delay*WEEK
        prior_mark = 100*1.02**(delay-1)
        close(trade.gross_traded_value, prior_mark)
        show("E delay "+str(delay), result.final_ledger.nav, prior_mark, prior_mark*1.01)

    # Week 0: a stock rally in the held return index, but a fall in the separate signal
    # series. Both a band breach and a stock exit are pending for the next week.
    weeks = (CONFIRM, CONFIRM + WEEK)
    stock = series("stocks", [(-1, 110), (0, 100), (1, 100)])
    gold = series("gold", [(-1, 100), (0, 100), (1, 100)])
    markets = {w: WeekMarket(w, dict(stocks=r, gold=0), 0) for w, r in zip(weeks, [.50, .15])}
    result = run_engine(EngineInputs(weeks, markets, dict(stocks=stock, gold=gold),
                        dict(stocks=params("stocks", .3), gold=params("gold", 0)),
                        dict(stocks=.5, gold=.5, btc=0, rf=0), 100.), StrategicHooks("band", 5))
    last = result.weeks[-1]
    assert [(t.asset, t.reason.value, t.pipeline_step) for t in last.trades] == [
        ("stocks", "signal_exit", 1), ("stocks", "band_rebalance", 3), ("gold", "band_rebalance", 3)]
    close(last.ledger_before_returns.stocks, 43.75)
    close(last.ledger_before_returns.rf_reserve_stocks, 18.75)
    close(last.ledger_before_returns.gold, 62.5)
    show("G exit + band", last.nav_end, 125+43.75*.15, 132.5+46.375*(115/110-1))

    # Off-calendar point skipped, overdue transaction retains its nominal key.
    gap = fixture("sell", delay=2, returns=(0., 0.), offsets=(1, 3))
    trade, = gap.trades
    assert (trade.nominal_execution_week, trade.week_key) == (CONFIRM+2*WEEK, CONFIRM+3*WEEK)
    assert ("stocks", CONFIRM+2*WEEK) in gap.skipped_signal_observations
    # Next return perturbation changes neither the queued trade nor its valuation.
    assert fixture("buy", returns=(.8,)).trades == fixture("buy", returns=(-.8,)).trades


def saved():
    evidence = ROOT / "research/17_a10_behavior/outputs"
    manifest = json.loads((evidence / "analysis_summary.json").read_text())["active"]
    equivalent = ROOT / "research/13_btc_return_scenarios/runs/20261130T183252_A_defensive_active_2018_2026_BTC100"
    for name in ("signals.csv", "weekly_portfolio.csv", "trades.csv"):
        assert (equivalent / name).read_bytes() == (A10 / name).read_bytes()
    for name, digest in manifest["sha256"].items():
        assert hashlib.sha256((A10 / name).read_bytes()).hexdigest() == digest
    weekly = {r["week_key"]: r for r in rows(A10 / "weekly_portfolio.csv")}
    signals = {(r["asset"], r["week_key"]): r for r in rows(A10 / "signals.csv")}
    inputs = rows(A10 / "weekly_normalized.csv")
    for ident, key, asset, gross in [("T0030", "2026-04-17", "stocks", 987685.45),
                                     ("T0026", "2025-11-21", "btc", 362151.49)]:
        event, = [r for r in rows(evidence / "transaction_events.csv") if r["event_id"] == ident]
        trade, = [r for r in rows(A10 / "trades.csv") if r["week_key"] == key and r["asset"] == asset]
        assert all(event[k] == value for k, value in trade.items())
        assert event["classification"] == "strategy_signal"
        close(round(float(trade["gross_traded_value"]), 2), gross)
        confirmation = signals[asset, trade["confirm_week"]]
        assert confirmation["scheduled_execution_week"] == trade["nominal_execution_week"] == key
        assert confirmation["confirmed_signal"] == "true"
        role, length, threshold = ("stocks_price", 40, .02) if asset == "stocks" else ("btc", 50, .04)
        window = [r for r in inputs if r["role"] == role and r["week_key"] <= trade["confirm_week"]][-length:]
        assert len(window) == length and window[-1]["available_at"] == confirmation["available_at"]
        close(float(window[-1]["value"]), float(confirmation["price"]))
        average = math.fsum(float(r["value"]) for r in window) / length
        for field, multiplier in [("sma", 1), ("lower_band", 1-threshold), ("upper_band", 1+threshold)]:
            close(average * multiplier, float(confirmation[field]))
        assert confirmation["effective_state"] != signals[asset, key]["effective_state"]
        t = {k:float(trade[k]) for k in ("gross_traded_value", "transaction_cost", "slippage",
             "net_cash_flow", "asset_value_after", "asset_value_before", "reserve_after", "reserve_before", "units")}
        unit_mark = 1.
        for week, record in weekly.items():
            if week == key:
                break
            dividend = float(record["dividend_return"]) if asset == "stocks" else 0.
            unit_mark *= 1 + (float(record["return_"+asset]) - dividend)
        close(unit_mark, t["gross_traded_value"]/t["units"])
        w = weekly[key]
        prior = weekly[trade["confirm_week"]]
        close(float(w["nav_start"]), float(prior["nav_end"]))
        close(t["asset_value_before"], float(prior["value_"+asset]))
        close(t["reserve_before"], float(prior["value_rf_reserve_"+asset]))
        close(t["reserve_after"], t["reserve_before"]+t["net_cash_flow"])
        positions = {a:float(prior["value_"+a]) for a in ("stocks","gold","btc")}
        positions[asset] = t["asset_value_after"]
        rf = sum(float(v) for k,v in prior.items() if k.startswith("value_rf")) + t["net_cash_flow"]
        close(sum(positions.values()) + rf, float(w["nav_before_returns"]))
        start = float(w["nav_start"])
        close(start-t["transaction_cost"]-t["slippage"], float(w["nav_after_signal"]))
        marked = sum(v*(1+float(w["return_"+a])) for a,v in positions.items()) + rf*(1+float(w["return_rf"]))
        close(marked, float(w["nav_after_returns"]))
        close(marked-float(w["dividend_tax"])-float(w["rf_interest_tax"]), float(w["nav_end"]))
        print(f"{ident}  gross {gross:.2f}  implied book unit {t['gross_traded_value']/t['units']:.9f}"
              f"  closing NAV {float(w['nav_end']):.2f}")
    stock = load_stocks_signal(ROOT / "input/data/US_STOCK_PRICE_WEEKLY_1885_2026.csv")
    premature = [p for p in stock.points if p.source == "Schwert" and p.available_at < p.source_date]
    assert len(premature) == 397
    point = premature[0]
    assert is_completed(point.week_key, point.available_at, point.week_key)
    print(f"{len(premature)} early Schwert labels; first as-of {point.available_at}, source {point.source_date}.")
    print("Saved A10 hashes and both NAV bridges verified.")


if __name__ == "__main__":
    synthetic()
    saved()
