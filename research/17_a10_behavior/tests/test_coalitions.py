"""Universal attribution uses audited coalitions; no test executes a portfolio simulation."""
from copy import deepcopy
from itertools import combinations, permutations
import json
from pathlib import Path
import shutil
import sys

import pytest
import yaml

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from attribution import REVIEWED_ENGINE, analyze_set, coalitions, coalition_key, reviewed_revision, shapley
from attribution_view import attribution_panel
from coalition_catalog import build_catalog
from coalition_evidence import ConfigEvidence, component_settings
from generate_coalitions import generate
from research_inventory import ASSETS, directory_records, discover

ROOT = HERE.parent
A10 = json.loads((ROOT/"17b1_signal_attribution/attribution_set.json").read_text())


@pytest.mark.parametrize("components",[subset for n in (1,2,3) for subset in combinations(ASSETS,n)])
def test_exact_coalitions_and_interactions(components):
    # Independent characteristic function: additive effects, +7 for each pair, -9 for the triple.
    effects = dict(stocks=-2,gold=10,btc=4)
    masks = coalitions(components)
    values = {k: 100+sum(effects[a] for a in group)+7*len(list(combinations(group,2)))-9*(len(group)==3)
              for k,group in masks.items()}
    for order in permutations(components):
        result = shapley(values,order)
        full = coalition_key(components)
        assert len(values)==2**len(components)
        assert result["total"]==values[full]-100
        assert sum(result[a] for a in components)==pytest.approx(result["total"])
        for a in components:
            assert result[a]==pytest.approx(effects[a]+3.5*(len(components)-1)-3*(len(components)==3))
        if len(components)==3:
            assert [result["interaction_"+k] for k in ("SG","SB","GB","SGB")]==[7,7,7,-9]
        if len(components)==2:
            assert result["interaction"]==7
    del values["P"]
    with pytest.raises(ValueError,match="every coalition"):
        shapley(values,components)


@pytest.fixture(scope="module")
def catalog():
    records=discover(ROOT)
    states, analyses, configs, issues=build_catalog(ROOT,records)
    assert not issues
    return records,states,analyses,configs


def test_real_sets_and_duplicates(catalog):
    records,states,analyses,_=catalog
    main={r["curated"] or r["name"]:r for r in records}
    for name,components,expected in [("G",["stocks"],["P","S"]),("H",["stocks"],["P","S"]),
                                     ("E20",["btc"],["P","B"]),("E_reference_active_2018_2026_BTC100",["btc"],["P","B"])]:
        rid=main[name]["id"]
        state=states[rid]
        assert state["components"]==components and state["status"]=="complete"
        summary,weekly,_=analyses[state["host"]]
        assert list(summary["sources"])==expected and len(weekly)==448
        assert summary["sources"][expected[-1]]["id"]==rid
        for metric, decomposition in summary["shapley"].items():
            assert decomposition[components[0]]==decomposition["total"]
    assert len(states[main["E20"]["id"]]["available"]["B"]) >= 2
    assert states[main["E20"]["id"]]["available"]["B"][0]==main["E20"]["id"]
    for name,missing in [("A05",["P","S","B"]),("C15",["S","B"]),("C20",["P","S","B"])]:
        state=states[main[name]["id"]]
        assert state["missing"]==missing and state["status"]=="missing" and state["generate"]
    assert analyses[main["A10"]["id"]][0]["set_id"]=="a10"
    assert all(states[r["id"]]["status"]=="dynamic" and not states[r["id"]]["generate"] for r in records if r["dynamic"])


def test_classification_engine_and_unknown(catalog):
    records,*_=catalog
    g=deepcopy(next(r for r in records if r["curated"]=="G"))
    assert component_settings(g)=={"stocks":0.5,"gold":0}
    assert reviewed_revision("efe190e9a9b0fc5337ba7fa597b07bd9980f7c66")
    assert not reviewed_revision("f"*40)
    for field,value in (("sell_fraction",None),("sell_fraction","nan"),("risk_off_action","target_fraction_of_sleeve")):
        bad=deepcopy(g)
        bad["signals"]["gold"][field]=value
        with pytest.raises(ValueError):component_settings(bad)


def test_three_player_weekly_panel():
    groups=list(ASSETS)
    spec=deepcopy(A10)
    spec["engine"]=REVIEWED_ENGINE
    spec.update(components=groups,enabled_fractions={a:1 for a in ASSETS},variants={})
    evidence={}
    for key,group in coalitions(groups).items():
        ref=dict(id=key,source=key)
        spec["variants"][key]=ref
        m=dict(after_tax_cagr=.1,after_tax_max_drawdown=.2,after_tax_sharpe=1,after_tax_calmar=1,
               turnover_annualized=.2,weekly_transactions=0,commissions=0,slippage=0,operational_cost=0,
               final_weekly_nav=100+len(group)**2,after_tax_terminal_wealth=99+len(group)**2)
        checks={"weekly calendar":["2026-01-02","2026-01-09"],"resolved configuration":{"portfolio":{},"tax":{}},
                "effective settings":{}}
        evidence[key]=({**ref,"signal_sale_fractions":{a:int(a in group) for a in ASSETS}}, checks,m,[100,m["final_weekly_nav"]],100)
    analysis=analyze_set(ROOT,spec,{},evidence)
    figs,html=attribution_panel(analysis)
    assert len(figs["signalNav"].data)==8 and len(figs["signalShapley"].data)==4
    assert "Interakcja SGB" in html and "SGB_nav" in analysis[1][-1]
    assert len(analysis[2])==8
    for a in ASSETS: assert analysis[1][-1]["shapley_"+a]==3


def test_config_generator_and_rediscovery(tmp_path):
    records=[]
    for key in ("P","B","SB"):
        ref=A10["variants"][key]
        shutil.copytree(ROOT/ref["source"],tmp_path/ref["source"])
        records.extend(directory_records(tmp_path,tmp_path/ref["source"]))
    states,analyses,configs,_=build_catalog(tmp_path,records)
    host=next(r for r in records if r["id"]==A10["variants"]["SB"]["id"])
    state=states[host["id"]]
    assert state["missing"]==["S"] and host["id"] not in analyses
    dest,manifest=generate(tmp_path,host,state,configs[host["id"]])
    assert generate(tmp_path,host,state,configs[host["id"]])[0]==dest
    new=yaml.safe_load((dest/"S.yaml").read_text())
    original=deepcopy(configs[host["id"]])
    original["signals"]["btc"]["sell_fraction"]=0
    original["report"].update(new["report"])
    assert new==original and manifest["source"]["id"]==host["id"]
    assert not (tmp_path/"17b1_2_coalitions/runs").exists()
    # Install existing S evidence under the new provenance and resolved config.
    # This exercises rediscovery without creating or changing any historical result.
    run=tmp_path/"17b1_2_coalitions/runs"/("20261202T130000_"+new["report"]["run_name"])
    shutil.copytree(ROOT/A10["variants"]["S"]["source"],run)
    old=yaml.safe_load((run/"config_resolved.yaml").read_text())
    (run/"config_resolved.yaml").write_text(yaml.safe_dump({**new,"config":old["config"]}))
    records.extend(directory_records(tmp_path,run))
    states,_,_,_=build_catalog(tmp_path,records)
    assert states[host["id"]]["status"]=="complete"
    with pytest.raises(ValueError,match="Istnieje"):
        generate(tmp_path,host,state,configs[host["id"]])


def test_grid_provenance_and_generation(tmp_path):
    source=next((ROOT/"07_stocks_signals").glob("*stocks_ma30_conf1"))
    directory=tmp_path/"07_stocks_signals"/source.name
    shutil.copytree(source,directory)
    r=list(directory_records(tmp_path,directory))[2]
    states,_,configs,_=build_catalog(tmp_path,[r])
    config=configs[r["id"]]
    assert config["signals"]["stocks"]["threshold_off"]==config["signals"]["stocks"]["threshold_on"]==.04
    assert states[r["id"]]["status"]=="summary"
    dest,_=generate(tmp_path,r,states[r["id"]],config)
    for key,fraction in (("P",0),("S",1)):
        settings=yaml.safe_load((dest/(key+".yaml")).read_text())["signals"]["stocks"]
        assert settings["sell_fraction"]==fraction and settings["threshold_on"]==.04
    path=directory/"scan_manifest.json"
    manifest=json.loads(path.read_text())
    manifest["grid_points"][2]["updates"]["signals.stocks.threshold_on"]=.02
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match="nadpisania"):
        ConfigEvidence().effective(directory,r)


def test_invalid_definition_does_not_break_other_sets(tmp_path):
    for ref in A10["variants"].values():
        shutil.copytree(ROOT/ref["source"],tmp_path/ref["source"])
    spec=deepcopy(A10)
    del spec["variants"]["B"]
    (tmp_path/"attribution_set.json").write_text(json.dumps(spec))
    states, analyses,_,issues=build_catalog(tmp_path,discover(tmp_path))
    assert issues and states[A10["variants"]["SB"]["id"]]["status"]=="invalid"
    assert A10["variants"]["SB"]["id"] not in analyses and A10["variants"]["B"]["id"] in analyses


def test_saved_one_component_deltas(catalog):
    records,_,analyses,_=catalog
    expected={"G":(-.85565,6.13815,-168803.77),"H":(-.08787,3.33330,-17787.61),"E20":(.16231,6.73886,45059.92)}
    for r in records:
        if r["curated"] in expected:
            summary=analyses[r["id"]][0]
            key=coalition_key(summary["components"])
            delta=summary["versus_passive"][key]
            cagr,drawdown,wealth=expected[r["curated"]]
            assert delta["cagr_difference_pp"]==pytest.approx(cagr,abs=.00001)
            assert delta["drawdown_reduction_pp"]==pytest.approx(drawdown,abs=.00001)
            assert delta["terminal_wealth_difference"]==pytest.approx(wealth,abs=.006)


def test_weight_grid_and_scalar_evidence(catalog):
    records,states,_,configs=catalog
    for r in records:
        if r["experiment"]=="09_weight_optimization" and r["grid_index"] and r["mode"]=="active":
            state=states[r["id"]]
            assert configs[r["id"]]["allocation"]["targets"]==r["allocation"]
            assert state["available"]=={} and state["scalar_candidates"]
            assert state["generate"] == (r["allocation"]["btc"]>0)


def test_discovery_rejects_changed_normalized_input(tmp_path):
    refs=[A10["variants"][k] for k in ("P","B")]
    for ref in refs:
        shutil.copytree(ROOT/ref["source"],tmp_path/ref["source"])
    with (tmp_path/refs[0]["source"]/"weekly_normalized.csv").open("a") as out:
        out.write("\n")
    states,analyses,_,_=build_catalog(tmp_path,discover(tmp_path))
    state=states[refs[1]["id"]]
    assert not analyses and state["missing"]==["P"]
    assert state["rejected"]==[{"id":refs[0]["id"],"fields":["normalized inputs"]}]


def test_partial_anchor_recognizes_existing_full_subsets(tmp_path):
    records=[]
    for key in ("P","B","SB"):
        ref=A10["variants"][key]
        directory=tmp_path/ref["source"]
        shutil.copytree(ROOT/ref["source"],directory)
        if key=="SB":
            for name in ("signals.csv","trades.csv","weekly_normalized.csv"):
                (directory/name).unlink()
        records.extend(directory_records(tmp_path,directory))
    states,analyses,_,_=build_catalog(tmp_path,records)
    rid=A10["variants"]["SB"]["id"]
    assert states[rid]["status"]=="partial" and states[rid]["missing"]==["S","SB"]
    assert set(states[rid]["available"])=={"P","B"} and rid not in analyses
