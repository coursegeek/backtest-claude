"""Validate saved coalition paths and allocate their performance differences. No simulation or price reconstruction."""
from datetime import date, timedelta
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import subprocess
from hashlib import sha256
import csv
import json
import math
import re

import yaml

from research_inventory import ASSETS, read_rows

# Public 17B.1 identifier sequence for consumers of the original A10 exports.
VARIANTS = ("P", "S", "B", "SB")
FILES = ("config_resolved.yaml", "data_manifest.json", "weekly_normalized.csv", "weekly_portfolio.csv",
         "trades.csv", "signals.csv", "terminal_settlement.json", "summary.csv")
NET_METRICS = ("after_tax_cagr", "after_tax_max_drawdown", "after_tax_sharpe", "after_tax_calmar",
               "after_tax_terminal_wealth")
FORMULAS = {
    "first_component": "((S-P)+(SB-B))/2", "second_component": "((B-P)+(SB-S))/2",
    "interaction": "SB-S-B+P", "total": "SB-P", "relative_nav_pct": "100*(NAV_variant/NAV_P-1)",
    "return_pct": "100*(ending_NAV/beginning_NAV-1)",
    "relative_period_pct": "100*((end/start)_variant/(end/start)_P-1)",
    "drawdown_reduction_pp": "100*(MDD_P-MDD_variant)",
    "drawdown_reduction_pct": "100*(MDD_P-MDD_variant)/MDD_P"
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


SYMBOL = {"stocks":"S", "gold":"G", "btc":"B"}
REVIEWED_ENGINE = {"spec_version":"3.1", "work/src":"edf9aa50eb57432cf3d19ea1836b40d54693a7af",
                   "work/backtest.py":"c83fb5252235f553b46923a1733b6e976275086e"}


def coalition_key(assets):
    members = set(assets)
    return "".join(SYMBOL[a] for a in ASSETS if a in members) or "P"


def coalitions(components):
    require(len(set(components)) == len(components) and set(components) <= SYMBOL.keys(),
            "Attribution: invalid signal components")
    return {coalition_key(group): group for size in range(len(components)+1)
            for group in combinations(components, size)}


@lru_cache(maxsize=128)
def reviewed_revision(revision):
    if not isinstance(revision, str) or not re.fullmatch("[0-9a-f]{40}", revision):
        return False
    result = subprocess.run(["git","-C",str(Path(__file__).resolve().parents[2]),"ls-tree",revision,
                             "--","work/src","work/backtest.py"], capture_output=True, text=True)
    objects = {line.split("\t")[1]: line.split()[2] for line in result.stdout.splitlines()}
    return result.returncode == 0 and all(objects.get(k) == REVIEWED_ENGINE[k] for k in ("work/src","work/backtest.py"))


def shapley(values, components):
    masks = coalitions(components)
    n = len(components)
    require(1 <= n <= 3 and masks.keys() == values.keys(), "Attribution requires every coalition")
    result = {}
    for asset in components:
        terms = []
        for key, group in masks.items():
            if asset in group:
                continue
            extended = coalition_key(a for a in components if a in group or a == asset)
            weight = math.factorial(len(group))*math.factorial(n-len(group)-1)/math.factorial(n)
            terms.append(weight*(values[extended]-values[key]))
        result[asset] = math.fsum(terms)
    total = values[coalition_key(components)]-values["P"]
    require(math.isclose(math.fsum(result.values()), total, rel_tol=1e-12, abs_tol=1e-8), "Shapley reconciliation failed")
    result["total"] = total
    for key, group in masks.items():
        if len(group) >= 2:
            result["interaction" if n == 2 else "interaction_"+key] = math.fsum(
                (-1)**(len(group)-len(sub))*values[k] for k,sub in coalitions(group).items())
    return result


def relative_pct(value, base):
    return 100*(value/base-1) if base else None


def load_variant(root, spec, key, inventory):
    ref = spec["variants"][key]
    record = inventory.get(ref["id"])
    require(record and record["source"] == ref["source"] and record["file"] == "summary.csv"
            and record["row"] == 2 and record["detail"] == "full", "missing full source record or ID/path mismatch")
    directory = root / ref["source"]
    hashes = {name: sha256((directory/name).read_bytes()).hexdigest() for name in FILES}
    config = yaml.safe_load((directory/"config_resolved.yaml").read_text())
    manifest = json.loads((directory/"data_manifest.json").read_text())
    terminal = json.loads((directory/"terminal_settlement.json").read_text())
    summary, = read_rows(directory/"summary.csv")
    weekly = read_rows(directory/"weekly_portfolio.csv")
    trades = [r for r in read_rows(directory/"trades.csv") if r["phase"] == "weekly"]
    version = manifest["code_version"]
    require(version["working_tree_dirty"] is False and reviewed_revision(version["git_commit"])
            and all(spec["engine"].get(k) == v for k,v in REVIEWED_ENGINE.items())
            and manifest["spec_version"] == summary["spec_version"] == spec["engine"]["spec_version"],
            "unverified engine revision, dirty tree or specification")
    market = manifest["sources"]
    funded = [a for a in ASSETS if spec["weights"][a] > 0]
    roles = {role for a in funded for role in (("stocks_price","stocks_return") if a == "stocks" else (a,))}
    require(roles <= {s["role"] for s in market}, "missing market sources")
    require(market and all(re.fullmatch("[0-9a-f]{64}", s["sha256"]) for s in market), "missing market source hash")

    enabled = coalitions(spec["components"])[key]
    fractions = {a: spec["enabled_fractions"][a] if a in enabled else 0.0 for a in funded}
    for asset, fraction in fractions.items():
        require(summary.get(f"signal_{asset}_risk_off_action") == "sell_fraction_current",
                f"unsupported {asset} signal action")
        require(float(summary[f"signal_{asset}_sell_fraction"]) == fraction, f"unexpected {asset} sale fraction")
        settings = config["signals"][asset]
        if "sell_fraction" in settings:
            require(settings.pop("sell_fraction") == fraction, f"unexpected configured {asset} sale fraction")
        for field in ("ma", "threshold_off", "threshold_on", "confirm_off", "confirm_on", "delay", "risk_off_action"):
            require(summary.get(f"signal_{asset}_{field}") not in (None, ""), f"missing {asset} {field}")
    # Output names and the file containing the resolved options are provenance, not engine settings.
    config["config"].pop("file", None)
    for field in ("run_name", "output_dir"):
        config["report"].pop(field, None)
    require([summary["rebalance_mode"], float(summary["rebalance_band_pp"]) if summary.get("rebalance_band_pp") else None] == spec["rebalance"], "rebalance mismatch")
    portfolio = config["portfolio"]
    require(portfolio["currency"] == "PLN", "expected PLN")
    require(config["tax"]["profile"] == summary["tax_profile"] == manifest["tax_profile"] and
            any(k.startswith("applied_") for k in summary), "missing or conflicting tax settings")
    require(config["engine"] and config["calendar"] and portfolio["initial_capital_pln"] == float(summary["initial_capital"]),
            "engine, calendar or initial capital mismatch")
    require([portfolio["rebalance"],portfolio["rebalance_band_pp"]] == spec["rebalance"], "configured rebalance mismatch")
    for field in ("transaction_cost_bps","slippage_bps"):
        require(portfolio[field] == float(summary[field]), f"configured {field} mismatch")
    for a, weight in spec["weights"].items():
        require(float(summary["target_"+a]) == weight and all(float(w["target_"+a]) == weight for w in weekly),
                f"{a} target mismatch")
    dates = [w["week_key"] for w in weekly]
    require(dates and dates == sorted(set(dates)) and all(date.fromisoformat(d).weekday() == 4 for d in dates)
            and len(dates) == int(summary["weeks"]), "invalid weekly calendar")
    require([dates[0], dates[-1]] == [summary["effective_first_week"], summary["effective_last_week"]]
            == [manifest["first_return_week"], manifest["last_return_week"]], "effective calendar mismatch")
    start = float(summary["weekly_path_start_nav"])
    ends = [float(w["nav_end"]) for w in weekly]
    require(all(math.isfinite(v) and v > 0 for v in [start, *ends]), "invalid weekly NAV")
    require([float(w["nav_start"]) for w in weekly] == [start, *ends[:-1]], "discontinuous weekly NAV")
    require(terminal["last_week"] == dates[-1] and float(summary["pre_terminal_nav"]) == terminal["pre_terminal_nav"]
            == ends[-1] and float(summary["after_tax_terminal_wealth"]) == terminal["after_tax_terminal_wealth"],
            "weekly NAV or settlement reconciliation failed")
    metrics = {m: float(summary[m]) for m in (*NET_METRICS, "turnover_annualized")}
    require(all(math.isfinite(v) for v in metrics.values()), "missing or nonfinite metric")
    metrics.update(final_weekly_nav=ends[-1], weekly_transactions=len(trades))
    require(len(trades) == sum(int(w["trades"]) for w in weekly) == int(summary["trade_count"]), "trade count mismatch")
    for field, column in (("commissions","transaction_cost"), ("slippage","slippage")):
        total = math.fsum(float(t[column]) for t in trades)
        weekly_total = math.fsum(float(w["transaction_costs" if field=="commissions" else field]) for w in weekly)
        require(math.isclose(total, weekly_total, abs_tol=1e-6), f"{field} reconciliation failed")
        metrics[field] = total
    metrics["operational_cost"] = metrics["commissions"] + metrics["slippage"]
    provenance = dict(**ref, run_name=summary["run_name"], source_files_sha256=hashes, code_version=version, signal_sale_fractions=fractions,
                      market_sources=[{k:s[k] for k in ("role","path","sha256")} for s in market])
    summary_settings = {k:v for k,v in summary.items() if k.startswith(("applied_", "target_", "tax_", "signal_"))
                        and not k.endswith(("_sell_fraction","_count")) and k!="tax_paid"}
    for field in ("transaction_cost_bps","slippage_bps","inception_date","effective_first_week","effective_last_week",
                  "initial_capital","investable_initial_capital","weekly_path_start_nav","signal_initial_state","tax_profile"):
        require(summary.get(field) not in (None,""), f"missing {field}")
        summary_settings[field] = summary[field]
    comparison = {"weekly calendar": dates, "resolved configuration": config, "effective settings": summary_settings,
                  "market sources": market, "normalized inputs": hashes["weekly_normalized.csv"],
                  "signal observations and state": hashes["signals.csv"],
                  "weekly market returns": [tuple(w[k] for k in ("return_stocks","return_gold","return_btc","return_rf",
                                                                  "dividend_return")) for w in weekly]}
    return provenance, comparison, metrics, ends, start


def differences(m, p):
    dd = p["after_tax_max_drawdown"]-m["after_tax_max_drawdown"]
    return dict(cagr_difference_pp=100*(m["after_tax_cagr"]-p["after_tax_cagr"]),
                drawdown_reduction_pp=100*dd, drawdown_reduction_pct=100*dd/p["after_tax_max_drawdown"]
                if p["after_tax_max_drawdown"] else None,
                final_nav_difference=m["final_weekly_nav"]-p["final_weekly_nav"],
                final_nav_difference_pct=relative_pct(m["final_weekly_nav"],p["final_weekly_nav"]),
                terminal_wealth_difference=m["after_tax_terminal_wealth"]-p["after_tax_terminal_wealth"],
                terminal_wealth_difference_pct=relative_pct(m["after_tax_terminal_wealth"],p["after_tax_terminal_wealth"]),
                additional_operational_cost=m["operational_cost"]-p["operational_cost"],
                additional_turnover_pp=100*(m["turnover_annualized"]-p["turnover_annualized"]))


def period_stats(rows):
    results = {}
    for key in (k.removesuffix("_start_nav") for k in rows[0] if k.endswith("_start_nav")):
        start = peak = rows[0][key+"_start_nav"]
        dd = 0
        for row in rows:
            end = row[key+"_nav"]
            peak = max(peak,end)
            dd = max(dd, 1-end/peak)
        results[key] = dict(beginning_nav=start, ending_nav=end, return_pct=relative_pct(end,start), max_drawdown_pct=100*dd)
    passive = results["P"]
    for m in results.values():
        m.update(return_difference_pp=m["return_pct"]-passive["return_pct"],
                 relative_period_pct=relative_pct(m["ending_nav"]/m["beginning_nav"],
                                                   passive["ending_nav"]/passive["beginning_nav"]),
                 drawdown_reduction_pp=passive["max_drawdown_pct"]-m["max_drawdown_pct"])
    return results


def annual_rows(weekly):
    result = []
    for year in sorted({int(w["week_key"][:4]) for w in weekly}):
        rows = [w for w in weekly if int(w["week_key"][:4])==year]
        jan = date(year,1,1)
        friday = jan + timedelta(days=(4-jan.weekday())%7)
        expected = []
        while friday.year == year:
            expected.append(friday.isoformat())
            friday += timedelta(days=7)
        partial = [w["week_key"] for w in rows] != expected
        for key, stats in period_stats(rows).items():
            result.append(dict(year=year, variant=key, partial=partial, first_week=rows[0]["week_key"],
                               last_week=rows[-1]["week_key"], weeks=len(rows), **stats))
    return result


def analyze_set(root, spec, inventory, evidence=None):
    components = spec["components"]
    variants = coalitions(components)
    require(1 <= len(components) <= 3 and set(spec["variants"]) == set(variants),
            "Attribution requires every compatible coalition")
    require(all(spec["weights"][a] > 0 and 0 < spec["enabled_fractions"].get(a,0) <= 1 for a in components),
            "Attribution: invalid enabled fractions")
    sources, metrics, paths, starts = {}, {}, {}, {}
    for key in variants:
        try:
            sources[key], checks, metrics[key], paths[key], starts[key] = (
                load_variant(root, spec, key, inventory) if evidence is None else evidence[spec["variants"][key]["id"]])
            require(all(sources[key][f] == spec["variants"][key][f] for f in ("id","source")), "source mismatch")
            if "verified_commits" in spec["engine"]:
                require(sources[key]["code_version"]["git_commit"] in spec["engine"]["verified_commits"],
                        "engine revision outside explicit definition")
            expected = {a: spec["enabled_fractions"][a] if a in variants[key] else 0 for a in ASSETS if spec["weights"][a] > 0}
            require(sources[key]["signal_sale_fractions"] == expected, "unexpected sale fractions")
            if key=="P":
                reference = checks
            else:
                for name, value in checks.items():
                    require(value == reference[name], f"incompatible {name}")
        except (ValueError, KeyError, OSError, TypeError) as error:
            raise ValueError(f"Attribution {spec['id']} / {key}: {error}") from error
    weekly = []
    peaks = starts.copy()
    for i, week in enumerate(reference["weekly calendar"]):
        row = dict(week_key=week)
        values = {k: paths[k][i] for k in variants}
        for k, nav in values.items():
            peaks[k] = max(peaks[k], nav)
            row.update({k+"_nav":nav, k+"_start_nav":paths[k][i-1] if i else starts[k],
                        k+"_drawdown_pct":100*(1-nav/peaks[k]), k+"_relative_nav_pct":relative_pct(nav,values["P"])})
        row.update({"shapley_"+k:v for k,v in shapley(values,components).items()})
        weekly.append(row)
    allocations = {}
    for field in (*NET_METRICS, "final_weekly_nav"):
        factor = {"after_tax_cagr":100, "after_tax_max_drawdown":-100}.get(field,1)
        allocations[field] = shapley({k:m[field]*factor for k,m in metrics.items()},components)
    summary = dict(schema_version=1, set_id=spec["id"], label=spec["label"], components=components,
                   inactive_assets=[a for a in ASSETS if a not in components and spec["weights"][a] > 0],
                   unfunded_assets=[a for a in ASSETS if spec["weights"][a] == 0], coalitions=variants, engine=spec["engine"],
                   strategic_weights=spec["weights"], rebalance=spec["rebalance"], sources=sources,
                   portfolio_settings=reference["resolved configuration"]["portfolio"],
                   tax_settings=reference["resolved configuration"]["tax"],
                   common_signal_parameters={k:v for k,v in reference["effective settings"].items()
                                             if k.startswith("signal_")},
                   compatibility_checks={k:"pass" for k in [*reference,"engine version","expected masks",
                                                             "strategic weights","weekly costs and terminal reconciliation"]},
                   observations=len(weekly), first_week=weekly[0]["week_key"], last_week=weekly[-1]["week_key"],
                   initial_nav=starts, metrics=metrics, versus_passive={k:differences(metrics[k],metrics["P"]) for k in variants},
                   shapley=allocations, formulas={**{k:v for k,v in FORMULAS.items() if k not in ("first_component","second_component","interaction","total") or components == ["stocks","btc"]},
                   "shapley":"sum_T |T|! (n-|T|-1)! / n! * (V(T+i)-V(T))",
                   "mobius":"I(U) = sum_{T subset U} (-1)^(|U|-|T|) V(T)", "full_difference":"V(N)-V(empty)"},
                   semantics=dict(metrics="Reported after-tax metrics. CAGR, MDD and annual turnover are decimal fractions.",
                                  attribution="CAGR and protection (-MDD) in percentage points; ratios in native units; wealth and NAV in PLN.",
                                  weekly="Booked pre-settlement NAV, drawdown magnitude and relative NAV in percent.",
                                  period="First included week's opening NAV to last close, opening NAV seeds the peak. No restart.",
                                  annual="Partial when the saved calendar does not cover every Friday in the year.",
                                  costs="PLN commissions and slippage on weekly trades. Terminal liquidation is excluded."))
    return summary, weekly, annual_rows(weekly)


def export_set(output, analysis):
    summary, weekly, annual = analysis
    directory = output/"attribution"/summary["set_id"]
    directory.mkdir(parents=True, exist_ok=True)
    (directory/"attribution_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    for name, rows in (("weekly",weekly),("annual",annual)):
        with (directory/f"attribution_{name}.csv").open("w",newline="",encoding="utf-8") as stream:
            writer = csv.DictWriter(stream,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
