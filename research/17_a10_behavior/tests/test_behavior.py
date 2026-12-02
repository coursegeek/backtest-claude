"""Offline regression and contract tests using saved evidence, never the engine."""
import csv
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from behavior_data import analyze
from plot_behavior import generate

ACTIVE = HERE.parent / "15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10"
PASSIVE = HERE.parent / "13_btc_return_scenarios/runs/20261130T183252_A_defensive_passive_2018_2026_BTC100"


class Dashboard(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.in_payload = False
        self.resources = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "src" in attrs or tag == "link":
            self.resources.append(attrs)
        self.in_payload = tag == "script" and attrs.get("id") == "analysis"

    def handle_data(self, data):
        if self.in_payload:
            self.data = json.loads(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_payload = False


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    out = tmp_path_factory.mktemp("dashboard")
    summary = generate(ACTIVE, PASSIVE, out)
    assert json.loads((out / "analysis_summary.json").read_text()) == summary
    return out, summary, Dashboard(out / "dashboard.html")


@pytest.fixture
def input_copy(tmp_path, result):
    path = tmp_path / "run"
    path.mkdir()
    for name in result[1]["active"]["sha256"]:
        shutil.copyfile(ACTIVE / name, path / name)
    return path


def records(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def test_source_fields_and_same_week_trades(result):
    out, summary, _ = result
    actual = records(out / "transaction_events.csv")
    original = records(ACTIVE / "trades.csv")
    assert [{k: row[k] for k in original[0]} for row in actual] == original
    assert len({r["event_id"] for r in actual}) == 32
    assert sum(r["week_key"] == "2024-01-05" for r in actual) == 3
    expected = {"signal_exit": ("strategy_signal", 10), "signal_reentry": ("strategy_signal", 9),
                "sell_to_pay": ("payment", 6), "band_rebalance": ("strategy_rebalance", 5),
                "terminal_liquidation": ("settlement", 2)}
    for reason, (classification, count) in expected.items():
        rows = [r for r in actual if r["reason"] == reason]
        assert len(rows) == count
        assert all(r["classification"] == classification and r["description"] for r in rows)
    assert summary["validation"]["unknown_reasons"] == []


def test_nav_reference_and_drawdowns(result):
    _, summary, page = result
    assert summary["event_counts"]["weekly_transactions"] == 30
    assert summary["event_counts"]["terminal_transactions"] == 2
    assert summary["event_counts"]["weekly_observations"] == 448
    assert summary["event_counts"]["signal_observations"] == 1344
    assert summary["event_counts"]["rebalances"] == 2
    assert summary["validation"]["a10_reference"] == "pass"
    assert not page.resources
    for role, name, path in [("active", "Aktywny", ACTIVE), ("benchmark", "Pasywny", PASSIVE)]:
        weekly = pd.read_csv(path / "weekly_portfolio.csv")
        initial = pd.read_csv(path / "summary.csv").iloc[0]
        series = pd.Series([initial.weekly_path_start_nav, *weekly.nav_end], dtype=float)
        figures = page.data["figures"]
        nav = next(t for t in figures["nav"]["data"] if t["name"] == name)
        dd = next(t for t in figures["drawdown"]["data"] if t["name"] == name)
        assert nav["x"] == [initial.inception_date, *weekly.week_key]
        assert nav["y"] == pytest.approx(series.tolist())
        assert dd["y"] == pytest.approx((series / series.cummax() - 1).tolist())
        terminal = next(t for t in figures["nav"]["data"] if t["name"] == name + " · po rozliczeniu")
        assert terminal["mode"] == "markers" and terminal["y"] == [summary[role]["after_tax_terminal_wealth"]]
        for file, digest in summary[role]["sha256"].items():
            assert hashlib.sha256((path / file).read_bytes()).hexdigest() == digest
    assert summary["active"]["final_weekly_nav"] == pytest.approx(3382761.39, abs=.01)
    assert summary["active"]["after_tax_terminal_wealth"] == pytest.approx(3097589.94, abs=.01)


def test_signal_linkage_and_availability(result):
    out, _, page = result
    source = {(s["asset"], s["week_key"]): s for s in records(ACTIVE / "signals.csv") if s["confirmed_signal"] == "true"}
    linked = [r for r in records(out / "transaction_events.csv") if r["confirm_week"]]
    assert len(linked) == 19
    assert len(source) == 28 and sum(a == "gold" for a, _ in source) == 9
    for row in linked:
        signal = source[row["asset"], row["confirm_week"]]
        assert row["signal_available_at"] == signal["available_at"] <= row["execution_week"]
        for field in ("price", "sma", "lower_band", "upper_band"):
            assert float(row["signal_"+field]) == pytest.approx(float(signal[field]))
    btc = page.data["figures"]["btc"]
    assert btc["layout"]["yaxis"]["type"] == "log"
    price = btc["data"][0]
    assert price["x"][0] == "2018-01-07" and price["customdata"][0][:2] == ["2018-01-05", "2018-01-07"]
    assert "2018-06-10" in next(t for t in btc["data"] if t["name"] == "Potwierdzenie")["x"]
    exit_trace = next(t for t in btc["data"] if t["name"] == "Wyjście na sygnał")
    assert exit_trace["x"][0] == "2018-06-15" and exit_trace["yaxis"] == "y2"
    assert not any(t["name"] == "Wyjście na sygnał" for t in page.data["figures"]["gold"]["data"])


def test_all_seven_exposures(result):
    weekly = pd.read_csv(ACTIVE / "weekly_portfolio.csv")
    fields = ["stocks", "gold", "btc", "rf_base", "rf_reserve_stocks", "rf_reserve_gold", "rf_reserve_btc"]
    traces = result[2].data["figures"]["composition"]["data"]
    for field, trace in zip(fields, traces):
        assert trace["y"] == pytest.approx((weekly["value_"+field] / weekly.nav_end).tolist())
    for components in zip(*(t["y"] for t in traces[:7])):
        assert sum(components) == pytest.approx(1, abs=1e-10)
    assert weekly.iloc[-1].weight_end_btc > .10 and traces[2]["y"][-1] == 0
    assert len(traces[7:]) == 4 and all(t["visible"] == "legendonly" for t in traces[7:])


def test_rebalance_links_and_costs(result):
    rows = records(result[0] / "rebalance_details.csv")
    events = records(result[0] / "transaction_events.csv")
    assert [r["trigger_source_week"] for r in rows] == ["2024-02-16", "2026-02-27"]
    assert [r["week_key"] for r in rows] == ["2024-02-23", "2026-03-06"]
    for row in rows:
        trades = json.loads(row["related_transactions"])
        assert [t["event_id"] for t in trades] == [
            t["event_id"] for t in events if t["reason"] == "band_rebalance" and t["week_key"] == row["week_key"]]
        assert sum(float(t["transaction_cost"]) for t in trades) == pytest.approx(float(row["transaction_costs"]))
        assert sum(float(t["slippage"]) for t in trades) == pytest.approx(float(row["slippage"]))
    assert json.loads(rows[0]["related_rf_transfers"]) == []
    transfer, = json.loads(rows[1]["related_rf_transfers"])
    assert transfer["destination"] == "rf_reserve_btc" and float(transfer["amount"]) == pytest.approx(68580.476)


@pytest.mark.parametrize(("file", "field"), [("trades.csv", "reason"), ("signals.csv", "available_at"),
                                            ("weekly_portfolio.csv", "value_rf_reserve_btc"),
                                            ("rebalance_events.csv", "weight_after_gold"), ("rf_transfers.csv", "amount")])
def test_missing_column(input_copy, file, field):
    path = input_copy / file
    frame = pd.read_csv(path)
    frame.drop(columns=field).to_csv(path, index=False)
    with pytest.raises(ValueError, match=rf"{file}: missing mandatory fields: {field}"):
        analyze(input_copy)


def test_invalid_confirm_week_rejected(input_copy):
    path = input_copy / "trades.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "confirm_week"] = "2018-06-22"  # Gold confirmation, different asset.
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="confirmed signal"):
        analyze(input_copy)


def test_accounting_error_rejected(input_copy):
    path = input_copy / "weekly_portfolio.csv"
    frame = pd.read_csv(path)
    frame.loc[0, "value_btc"] += 1
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match="sum to NAV"):
        analyze(input_copy)


def test_unknown_reason_preserved_reported_and_reference_fails(input_copy, tmp_path):
    path = input_copy / "trades.csv"
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    frame.loc[0, "reason"] = "new_reason"
    frame.to_csv(path, index=False)
    out = tmp_path / "export"
    cli = subprocess.run([sys.executable, HERE / "plot_behavior.py", "--run-dir", input_copy, "--output-dir", out],
                         capture_output=True, text=True)
    assert cli.returncode != 0 and "new_reason" in cli.stderr
    event = records(out / "transaction_events.csv")[0]
    assert event["reason"] == "new_reason" and event["classification"] == "unknown"
    checks = json.loads((out / "analysis_summary.json").read_text())["validation"]
    assert checks["unknown_reasons"] == ["new_reason"] and checks["a10_reference"] == "fail"


def test_reuse_without_benchmark_or_inception(tmp_path):
    summary = generate(PASSIVE, None, tmp_path, inception=False)
    assert summary["benchmark"] is None and "a10_reference" not in summary["validation"]
    assert summary["event_counts"]["weekly_transactions"] == 9
    page = Dashboard(tmp_path / "dashboard.html")
    assert page.data["figures"]["nav"]["data"][0]["x"][0] == "2018-01-05"
    assert len(page.data["figures"]["drawdown"]["data"]) == 1
    assert len(page.data["figures"]["timeline"]["data"]) >= 2


def test_source_directory_protected(input_copy):
    with pytest.raises(ValueError, match="overlaps source"):
        generate(input_copy, None, input_copy)


def test_empty_event_logs(input_copy, tmp_path):
    for name in ["trades.csv", "rebalance_events.csv", "rf_transfers.csv"]:
        path = input_copy / name
        frame = pd.read_csv(path, nrows=0)
        frame.to_csv(path, index=False)
    path = input_copy / "summary.csv"
    summary = pd.read_csv(path, dtype=str, keep_default_na=False)
    summary.loc[0, ["run_name", "trade_count", "terminal_trade_count"]] = ["empty_fixture", "0", "0"]
    summary.to_csv(path, index=False)
    out = tmp_path / "empty"
    generated = generate(input_copy, None, out)
    assert generated["event_counts"]["weekly_transactions"] == 0
    assert records(out / "rebalance_details.csv") == [] and records(out / "transaction_events.csv") == []
    assert Dashboard(out / "dashboard.html").data["events"] == []


def test_category_counts_symbols_and_grouped_hover(result):
    import re

    _, summary, page = result
    expected = {"signal_exit": ("triangle-down", True), "signal_reentry": ("triangle-up", True),
                "band_rebalance": ("diamond", True), "sell_to_pay": ("square", False),
                "terminal_liquidation": ("x", False)}
    events = page.data["events"]
    figures = page.data["figures"]
    nav = dict(zip(figures["nav"]["data"][0]["x"], figures["nav"]["data"][0]["y"]))
    for reason, (symbol, visible) in expected.items():
        group = [r for r in events if r["reason"] == reason]
        category = page.data["categories"][reason]
        assert category["count"] == len(group)
        assert category["visible"] is visible
        for chart in ("nav", "timeline", "stocks", "gold", "btc"):
            rows = group if chart in ("nav", "timeline") else [r for r in group if r["asset"] == chart]
            traces = [t for t in figures[chart]["data"] if t.get("meta", {}).get("reason") == reason]
            ids = []
            for trace in traces:
                assert trace["marker"]["symbol"] == symbol
                assert trace["marker"]["color"] == category["color"]
                assert trace["visible"] is visible
                for week, value, hover in zip(trace["x"], trace["y"], trace["text"]):
                    matches = re.findall(r"\bT\d{4}\b", hover)
                    assert matches and week in hover and reason in hover
                    if chart == "nav":
                        assert value == nav[week]
                        assert matches == [r["event_id"] for r in rows if r["execution_week"] == week]
                    ids.extend(matches)
            assert sorted(ids) == sorted(r["event_id"] for r in rows)
    assert summary["event_counts"]["confirmations"] == 28
    assert summary["validation"]["confirmation_links"] == 19
    assert page.data["lastPortfolioWeek"] == "2026-07-31"
    assert page.data["range"][-1] == "2026-08-02"
    assert figures["composition"]["layout"]["yaxis"]["range"] == [0, 1]


def test_mixed_reason_nav_week_uses_distinct_lanes():
    from behavior_charts import figure, nav_trades

    portfolio, _, _, events, _, _ = analyze(ACTIVE)
    rows = events.iloc[:2].copy()
    rows.loc[rows.index[1], ["execution_week", "reason"]] = [rows.execution_week.iloc[0], "sell_to_pay"]
    fig = figure("NAV")
    nav_trades(fig, portfolio.weekly, rows)
    assert len(fig.data) == 2
    assert all(t.yaxis == "y2" and list(t.x) == [rows.execution_week.iloc[0]] for t in fig.data)
    assert {t.y[0] for t in fig.data} == {0, 1}
    assert fig.layout.yaxis.domain[0] > fig.layout.yaxis2.domain[1]


def test_regenerated_analytical_exports_match_reference(result):
    out, summary, _ = result
    reference = HERE / "outputs"
    for name in ("transaction_events.csv", "rebalance_details.csv"):
        pd.testing.assert_frame_equal(pd.read_csv(out / name), pd.read_csv(reference / name),
                                      check_exact=False, rtol=1e-13, atol=1e-12)
    baseline = json.loads((reference / "analysis_summary.json").read_text())
    for role, run in [("active", ACTIVE), ("benchmark", PASSIVE)]:
        expected = baseline[role]
        assert Path(expected["path"]).name == run.name
        expected["path"] = str(run.resolve())
        # Supported pandas versions can differ in the last bit when reconciling balances.
        expected["max_nav_identity_error"] = pytest.approx(expected["max_nav_identity_error"], abs=1e-9)
    assert summary == baseline
