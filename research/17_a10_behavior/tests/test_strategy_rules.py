"""Saved-source regressions for strategy rules, independent of analytical matching."""
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from research_inventory import directory_records
from strategy_rules import strategy_rules


def records(experiment, pattern):
    directory, = (HERE.parent / experiment).glob(pattern)
    return list(directory_records(HERE.parent, directory))


def test_published_stocks_scan():
    rows = records("07_stocks_signals", "*_stocks_ma30_conf1")
    for item, threshold, index in zip(rows, [0, .02, .04], [1, 2, 3], strict=True):
        rules = item["rules"]
        assert list(rules["profiles"]) == ["stocks"] and rules["weights"]["stocks"] == [1]
        assert rules["profiles"]["stocks"] == [dict(ma=30, threshold_off=threshold, threshold_on=threshold,
            confirm_off=1, confirm_on=1, delay=1, sell_fraction=1, risk_off_action="sell_fraction_current",
            risk_off_target="rf_reserve_by_asset")]
        assert rules["rebalance"] == [["signal-only", None]]
        scan = rules["scan"]
        assert scan["kind"] == "threshold-scan" and scan["parameter"] == "signals.stocks.threshold_off=threshold_on"
        assert int(scan["index"]) == index and float(scan["value"]) == threshold


def test_a10_signal_semantics():
    item, = records("15c_fixed_benchmarks", "runs/*_FIXED_A_defensive_BTC10")
    rules = item["rules"]
    assert item["id"] == "c90658ee66153862120315c5"
    assert rules["weights"] == dict(stocks=[.6], gold=[.3], btc=[.1], rf=[0])
    assert rules["rebalance"] == [["band", 15]] and rules["costs"] == [10, 5]
    assert rules["initial"] == "reconstruct_history" and rules["frequency"] == "weekly"
    for asset, ma, threshold, confirm, sale in [("stocks",40,.02,1,.5), ("gold",50,0,4,0), ("btc",50,.04,1,1)]:
        p, = rules["profiles"][asset]
        assert (p["ma"], p["threshold_off"], p["threshold_on"], p["confirm_off"], p["confirm_on"],
                p["delay"], p["sell_fraction"]) == (ma, threshold, threshold, confirm, confirm, 1, sale)


def test_asymmetric_missing_and_row_override(tmp_path):
    study = tmp_path / "ambiguous_name_ma99"
    study.mkdir()
    (study / "config_resolved.yaml").write_text("signals:\n  stocks: {ma_length: 99, threshold: 0.9}\n")
    (study / "scan_manifest.json").write_text(json.dumps(dict(scan_type="threshold-scan", grid_points=[
        dict(grid_index=7, value=.04, updates={"signals.stocks.threshold_off":.04,"signals.stocks.threshold_on":.04})])))
    with (study / "grid_results.csv").open("w") as f:
        csv.writer(f).writerows([["grid_index","weight_stocks","signal_stocks_threshold_on",
            "signal_stocks_confirm_off","signal_stocks_confirm_on","signal_stocks_sell_fraction"],
            [7,1,.08,2,4,0], [8,1,"",1,"",""]])
    seven, eight = directory_records(tmp_path, study)
    p, = seven["rules"]["profiles"]["stocks"]
    assert (p["threshold_off"],p["threshold_on"],p["confirm_off"],p["confirm_on"],p["sell_fraction"]) == (.04,.08,2,4,0)
    assert p["ma"] is None and p["delay"] is None and p["risk_off_target"] is None
    other, = eight["rules"]["profiles"]["stocks"]
    assert other["threshold_off"] is other["threshold_on"] is other["sell_fraction"] is None


def test_walk_forward_selected_rows_only():
    item, = records("15b_walk_forward_risk", "runs/*_WF_C_moderate_active_5Y_DD25")
    rules = item["rules"]
    assert rules["weights"]["btc"] == [.15,.2]
    assert rules["optimization"] == dict(objective="after_tax_cagr",limit=.25,limit_recorded=True,
                                         train_years=5,test_years=1,step_years=1)
    assert len(rules["periods"])==9 and len(rules["profiles"]["stocks"])==1
    # Distinct winners have complementary settings. The summary describes neither selection.
    item = dict(item,weights={"stocks":[1], "gold":[0], "btc":[0],"rf":[0]})
    windows = [dict(window_id=str(i), selected_grid_index="4", selected_weight_stocks=1,
                    selected_threshold="stocks=0.07") for i in [1,2,3]]
    selected = {("1","4"):dict(signal_stocks_ma=20,signal_stocks_confirm_on=4,signal_stocks_threshold_off=.02),
                ("2","4"):dict(signal_stocks_ma=50,signal_stocks_confirm_on=1,signal_stocks_threshold_on=.09),
                ("3","5"):dict(signal_stocks_ma=99)}
    rules = strategy_rules(item,{"signal_stocks_ma":"70"}, {}, {}, {}, windows, selected)
    p1,p2,missing = rules["profiles"]["stocks"]
    assert (p1["ma"],p1["confirm_on"],p1["threshold_off"]) == (20,4,.02)
    assert (p2["ma"],p2["confirm_on"],p2["threshold_off"],p2["threshold_on"]) == (50,1,.07,.09)
    assert missing["ma"] is missing["threshold_on"] is None and missing["threshold_off"] == .07
    assert [w["profiles"]["stocks"] for w in rules["periods"]] == [0,1,2]
