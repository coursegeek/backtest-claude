"""Research discovery, comparability and chart regressions using saved evidence."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd
import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from behavior_charts import relative_performance
from behavior_data import load_portfolio
from plot_behavior import comparison_stats, generate
from research_inventory import CURATED, discover, match_benchmarks, read_rows, record


@pytest.fixture(scope="module")
def inventory():
    rows = discover(HERE.parent)
    match_benchmarks(rows)
    return rows


def test_recursive_inventory_and_provenance(inventory):
    assert len({r["id"] for r in inventory}) == len(inventory) == 524
    added = [r for r in inventory if r["experiment"] == "17b1_signal_attribution"]
    assert {r["name"] for r in added if r["detail"] == "full"} == {"A10_STOCKS_ONLY", "A10_BTC_ONLY"}
    inventory = [r for r in inventory if r["experiment"] != "17b1_signal_attribution"]
    assert len(inventory) == 522
    assert Counter(r["detail"] for r in inventory) == {"full":106, "partial":65, "summary":351}
    assert len({r["experiment"] for r in inventory}) == 18
    assert {r["curated"] for r in inventory if r["curated"]} == set(CURATED.values())
    assert all(r["detail"] == "summary" for r in inventory if r["grid_index"])
    assert len([r for r in inventory if r["grid_index"]]) == 345
    a10 = next(r for r in inventory if r["curated"] == "A10")
    same = [r for r in inventory if r["equivalent"] == a10["equivalent"]]
    assert len(same) == len({r["source"] for r in same}) == 3
    assert {r["detail"] for r in same} == {"full","partial"}
    for r in same:
        source = read_rows(HERE.parent / r["source"] / r["file"])[r["row"]-2]
        assert source["run_name"] == r["name"]
        assert float(source["after_tax_terminal_wealth"]) == r["metrics"]["after_tax_terminal_wealth"]


def test_incomplete_nested_grid(tmp_path):
    directory = tmp_path / "study" / "nested" / "batch"
    directory.mkdir(parents=True)
    (directory / "grid_results.csv").write_text("run_name,grid_index,cagr,trade_count\nexample,7,,0\n")
    item, = discover(tmp_path)
    assert item["detail"] == "summary" and item["metrics"]["cagr"] is None
    assert item["metrics"]["trade_count"] == 0
    assert item["allocation_mode"] is None and item["mode"] is None and item["match"] is None
    assert item["period"] is None and item["scenario"] is None


@pytest.mark.parametrize("difference", ["period","tax","cost","slippage","weight","source","scenario","band",
                                         "capital","sales","calendar","dates"])
def test_match_requires_compatible_evidence(inventory, difference):
    active = next(r for r in inventory if r["curated"] == "A10").copy()
    passive = next(r for r in inventory if r["id"] == active["benchmark"])
    base = HERE.parent / passive["source"]
    summary, = read_rows(base / "summary.csv")
    config = yaml.safe_load((base / "config_resolved.yaml").read_text())
    manifest = json.loads((base / "data_manifest.json").read_text())
    dates_key = passive["dates_key"]
    if difference == "period": summary["effective_first_week"] = "2018-01-12"
    elif difference == "tax": config["tax"]["individual"]["dividend_rate"] = .01
    elif difference == "cost": summary["transaction_cost_bps"] = "9"
    elif difference == "slippage": summary["slippage_bps"] = "4"
    elif difference == "weight": summary.update(target_btc="0.05", target_stocks="0.65")
    elif difference == "source": manifest["sources"][0]["sha256"] = "different"
    elif difference == "scenario": manifest["sources"][0]["path"] = "BTC_ZERO_weekly.csv"
    elif difference == "band": summary["rebalance_band_pp"] = "10"
    elif difference == "capital": summary["initial_capital"] = "2000000"
    elif difference == "sales": summary["signal_gold_sell_fraction"] = ".25"
    elif difference == "calendar": config["calendar"]["week_key"] = "Sunday"
    elif difference == "dates": dates_key = "different"
    candidate = record(HERE.parent, base / "summary.csv", summary, 2, config, manifest, set(passive["evidence"]),
                       dates_key, [])
    match_benchmarks([active, candidate])
    assert active["benchmark"] is None


def test_dynamic_weights_and_summary_comparators(inventory):
    wf = next(r for r in inventory if r["curated"] == "C-WF 5Y DD25")
    assert wf["dynamic"] and wf["allocation_mode"] == "walk-forward" and wf["benchmark"] is None
    weekly = read_rows(HERE.parent / wf["source"] / "weekly_portfolio.csv")
    assert wf["weights"]["btc"] == sorted({float(r["target_btc"]) for r in weekly}) == [.15,.2]
    targets = {c["week"]: c["weights"] for c in wf["changes"]}
    for row in weekly:
        if row["week_key"] in targets:
            current = targets[row["week_key"]]
        assert current == [float(row["target_"+a]) for a in ("stocks","gold","btc","rf")]
    assert any(r["benchmark"] for r in inventory if r["grid_index"])
    assert next(r for r in inventory if r["curated"] == "C20")["benchmark"] is None


def test_single_asset_sparse_portfolio(tmp_path):
    # A saved fixture with only stocks and base RF, including a zero-cost empty transaction log.
    summary = dict(run_name="stocks_only", inception_date="2020-01-03", weekly_path_start_nav=100,
                   weeks=1, pre_terminal_nav=110, after_tax_terminal_wealth=110, trade_count=0, terminal_trade_count=0,
                   target_gold=0,target_btc=0,target_rf=0,target_stocks=1, signal_stocks_ma=2,
                   signal_stocks_threshold_off=0,signal_stocks_threshold_on=0,signal_stocks_sell_fraction=0)
    pd.DataFrame([summary]).to_csv(tmp_path / "summary.csv",index=False)
    pd.DataFrame([dict(week_key="2020-01-10", nav_end=110, value_stocks=110, value_rf_base=0,
                       value_rf_reserve_stocks=0,target_stocks=1)]).to_csv(tmp_path / "weekly_portfolio.csv",index=False)
    (tmp_path / "terminal_settlement.json").write_text(json.dumps(dict(pre_terminal_nav=110,after_tax_terminal_wealth=110,last_week="2020-01-10")))
    (tmp_path / "config_resolved.yaml").write_text(yaml.safe_dump({k:{} for k in ("allocation","portfolio","signal","signals","tax")}))
    p = load_portfolio(tmp_path)
    assert p.identity_error == 0 and p.weekly.exposure_stocks.tolist() == [1]
    assert "exposure_btc" not in p.weekly


def test_comparison_uses_common_weeks_and_settlement():
    def portfolio(dates,values):
        return SimpleNamespace(weekly=pd.DataFrame(dict(week_key=dates, nav_end=values)))
    active = portfolio(["2020-01-03","2020-01-10","2020-01-17"],[100,110,140])
    passive = portfolio(["2020-01-17","2020-01-03"],[125,100])
    t, = relative_performance(active,passive).data
    assert list(t.x) == ["2020-01-03","2020-01-17"] and list(t.y) == pytest.approx([0,12])
    stats = comparison_stats(dict(cagr=.12,max_drawdown=.15,pre_terminal_nav=140,after_tax_terminal_wealth=120),
                             dict(cagr=.1,max_drawdown=.2,pre_terminal_nav=125,after_tax_terminal_wealth=118))
    assert stats["cagr"][2] == pytest.approx(2)
    assert stats["reduction_pp"] == pytest.approx(5) and stats["reduction_pct"] == pytest.approx(25)
    assert stats["pre_terminal_nav"][2] == 15 and stats["after_tax_terminal_wealth"][2] == 2
    assert comparison_stats({}, {"max_drawdown":0})["reduction_pct"] is None


def test_cli_rejects_incompatible_passive(inventory, tmp_path):
    a10 = next(r for r in inventory if r["curated"] == "A10")
    wrong = next(r for r in inventory if r["name"] == "A_defensive_passive_2018_2026_BTC90")
    with pytest.raises(ValueError,match="Incompatible"):
        generate(HERE.parent / a10["source"], HERE.parent / wrong["source"], tmp_path)


def test_a10_net_and_pre_tax_comparisons(inventory):
    active = next(r for r in inventory if r["curated"] == "A10")
    passive = next(r for r in inventory if r["id"] == active["benchmark"])
    stats = comparison_stats(active["metrics"], passive["metrics"])
    assert stats["after_tax_cagr"] == pytest.approx([14.07445,13.65117,.42328],abs=.00002)
    assert stats["after_tax_max_drawdown"] == pytest.approx([20.86561,32.98801,-12.12240],abs=.00002)
    assert stats["after_tax_reduction_pct"] == pytest.approx(36.75,abs=.01)
    assert stats["after_tax_terminal_wealth"][2] == pytest.approx(97309.53,abs=.01)
    assert stats["cagr"][2] == pytest.approx(.19807,abs=.00002)
    assert stats["pre_terminal_nav"][2] == pytest.approx(-37275.61,abs=.01)
    assert stats["final_wealth_pre_tax"][2] != stats["after_tax_terminal_wealth"][2]
    missing = comparison_stats({"cagr":.23}, {"cagr":.2,"after_tax_max_drawdown":0})
    assert missing["after_tax_cagr"] == [None,None,None]
    assert missing["after_tax_reduction_pct"] is None
