"""Independent references and failure cases for the four saved A10 simulations."""
import csv
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from attribution import FILES, VARIANTS, analyze_set, annual_rows, period_stats, shapley
from research_inventory import directory_records

ROOT = HERE.parent
SPEC = json.loads((ROOT/"17b1_signal_attribution/attribution_set.json").read_text())


@pytest.fixture(scope="module")
def inventory():
    return {r["id"]:r for ref in SPEC["variants"].values()
            for r in directory_records(ROOT,ROOT/ref["source"])}


@pytest.fixture(scope="module")
def analysis(inventory):
    return analyze_set(ROOT,SPEC,inventory)


def test_reference_values_and_reconciliation(analysis):
    summary, weekly, annual = analysis
    assert len(weekly)==448 and len(annual)==36
    for i,k in enumerate(VARIANTS):
        m=summary["metrics"][k]
        assert m["after_tax_cagr"]*100==pytest.approx([13.651170,12.725001,14.628250,14.074453][i],abs=1e-6)
        assert m["after_tax_max_drawdown"]*100==pytest.approx([32.988008,28.964976,24.907621,20.865606][i],abs=1e-6)
        assert m["after_tax_terminal_wealth"]==pytest.approx([3000280.41,2796725.29,3229109.19,3097589.94][i],abs=.006)
        assert m["operational_cost"]==pytest.approx([1397.41,10407.99,2890.28,13839.25][i],abs=.006)
        assert m["weekly_transactions"]==[9,30,13,30][i]
        assert m["final_weekly_nav"]==weekly[-1][k+"_nav"]!=m["after_tax_terminal_wealth"]
        assert weekly[-1][k+"_relative_nav_pct"]==pytest.approx([0,-10.63,6.73,-1.09][i],abs=.005)
        assert all(w[k+"_relative_nav_pct"] == pytest.approx((w[k+"_nav"]/w["P_nav"]-1)*100) for w in weekly)
        assert len(summary["sources"][k]["source_files_sha256"])==len(FILES)
    assert summary["inactive_assets"]==["gold"]
    for field, a,b,tol in [("after_tax_cagr",-.739983,1.163266,1e-6),
                            ("after_tax_max_drawdown",4.032524,8.089879,1e-6),
                            ("after_tax_terminal_wealth",-167537.18,264846.72,.006)]:
        result=summary["shapley"][field]
        assert [result["stocks"],result["btc"]]==pytest.approx([a,b],abs=tol)
    for field, result in summary["shapley"].items():
        factor={"after_tax_cagr":100,"after_tax_max_drawdown":-100}.get(field,1)
        p,s,b,sb=[summary["metrics"][k][field]*factor for k in VARIANTS]
        assert result["total"]==pytest.approx(sb-p)
        assert result["interaction"]==pytest.approx(sb-s-b+p)
        assert result["stocks"]+result["btc"]==pytest.approx(sb-p)
    for w in weekly:
        assert w["shapley_stocks"]+w["shapley_btc"]==pytest.approx(w["SB_nav"]-w["P_nav"],abs=1e-8)
    assert {r["year"] for r in annual if r["partial"]}=={2026}
    assert period_stats(weekly)["SB"]["drawdown_reduction_pp"]==pytest.approx(12.122403,abs=1e-6)


def test_period_uses_opening_peak_and_local_growth():
    # Different pre-window balances ensure the period comparison does not use ending wealth ratios.
    rows=[dict(week_key=d) for d in ["2020-03-06","2020-03-13"]]
    for k in VARIANTS:
        a,b,c=(100,80,120) if k=="P" else (200,190,228)
        rows[0].update({k+"_start_nav":a,k+"_nav":b})
        rows[1].update({k+"_start_nav":b,k+"_nav":c})
    r=period_stats(rows)["S"]
    assert r==pytest.approx(dict(beginning_nav=200,ending_nav=228,max_drawdown_pct=5,return_pct=14,
                                 drawdown_reduction_pp=15,return_difference_pp=-6,relative_period_pct=-5))
    assert all(r["partial"] for r in annual_rows(rows))
    assert shapley(dict(P=3,S=3,B=3,SB=13),["stocks","btc"])==dict(stocks=5,btc=5,total=10,interaction=10)


@pytest.mark.parametrize("change",["absent","wrong_id","missing_mask","same_name_wrong_path","three_players"])
def test_incomplete_or_unbound_sets(inventory,change):
    spec=deepcopy(SPEC)
    if change=="absent":
        inventory={k:v for k,v in inventory.items() if k!=spec["variants"]["S"]["id"]}
    elif change=="wrong_id":
        spec["variants"]["S"]["id"]=spec["variants"]["SB"]["id"]
    elif change=="missing_mask":
        del spec["variants"]["B"]
    elif change=="three_players":
        spec["components"].append("gold")
    else:
        spec["variants"]["S"]["source"] += "-copy"
    with pytest.raises(ValueError,match="Attribution|eight compatible"):
        analyze_set(ROOT,spec,inventory)


@pytest.mark.parametrize("change,expected",[
    ("weekly_calendar","calendar"),("market_hash","market sources"),("normalized","normalized inputs"),
    ("engine","engine revision"),("dirty","dirty tree"),("allocation","target mismatch"),
    ("signal","effective settings"),("mask","sale fraction"),("band","rebalance"),("tax","configuration"),
    ("capital","capital"),("cost","transaction_cost_bps"),("slip","slippage_bps")])
def test_incompatible_evidence(tmp_path,inventory,change,expected):
    import yaml
    for variant,ref in SPEC["variants"].items():
        dest=tmp_path/ref["source"];dest.parent.mkdir(parents=True,exist_ok=True)
        if variant=="B":
            dest.mkdir()
            for name in FILES:
                shutil.copyfile(ROOT/ref["source"]/name,dest/name)
        else:
            dest.symlink_to(ROOT/ref["source"],target_is_directory=True)
    directory=tmp_path/SPEC["variants"]["B"]["source"]
    def change_csv(name,index,field,value):
        path=directory/name
        with path.open() as stream: rows=list(csv.DictReader(stream))
        rows[index][field]=value
        with path.open("w",newline="") as stream:
            writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    if change in ("engine","dirty","market_hash"):
        path=directory/"data_manifest.json";data=json.loads(path.read_text())
        if change=="market_hash": data["sources"][0]["sha256"]="a"*64
        else: data["code_version"]["git_commit" if change=="engine" else "working_tree_dirty"]="unknown" if change=="engine" else True
        path.write_text(json.dumps(data))
    elif change=="normalized":
        with (directory/"weekly_normalized.csv").open("a") as f:f.write("\n")
    elif change=="weekly_calendar":
        change_csv("weekly_portfolio.csv",1,"week_key","2018-01-13")
    elif change=="allocation":
        change_csv("weekly_portfolio.csv",100,"target_stocks","0.55")
    elif change in ("signal","mask","band"):
        field={"signal":"signal_gold_confirm_off","mask":"signal_btc_sell_fraction","band":"rebalance_band_pp"}[change]
        change_csv("summary.csv",0,field,"3")
    else:
        path=directory/"config_resolved.yaml";data=yaml.safe_load(path.read_text())
        if change=="tax":data["tax"]["individual"]["capital_gains_rate"]=.21
        else:data["portfolio"][{"capital":"initial_capital_pln","cost":"transaction_cost_bps","slip":"slippage_bps"}[change]]=20
        path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError,match=f"a10 / B: .*{expected}"):
        analyze_set(tmp_path,SPEC,inventory)


def test_theme_presentation_preserves_analytical_exports(analysis,tmp_path):
    from attribution import export_set
    from attribution_view import attribution_panel
    from hashlib import sha256
    before,after=tmp_path/"before",tmp_path/"after"
    export_set(before,analysis)
    attribution_panel(analysis)
    export_set(after,analysis)
    for path in before.rglob("attribution_*.*"):
        assert path.read_bytes()==(after/path.relative_to(before)).read_bytes()
    # Archived A10 weekly and annual files from 17B.1.2.
    for name,digest in [("weekly","31513d8763bcb9fd2dc8587ab8a3ab9834cccc48259eab1da0ac1d3e2319e69b"),
                        ("annual","b602be22f464baca7ac9ca739cf966e380d74b046d4ef9ca69a489866cc8e6eb")]:
        assert sha256((after/"attribution/a10"/f"attribution_{name}.csv").read_bytes()).hexdigest()==digest
