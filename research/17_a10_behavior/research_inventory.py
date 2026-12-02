"""Inventory of saved research evidence. Paths and IDs are relative to the research root."""
import csv
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import yaml

from behavior_data import ASSETS, SLEEVES
from strategy_rules import strategy_rules

WEEKLY_FILES = {"weekly_portfolio.csv", "terminal_settlement.json", "config_resolved.yaml"}
AUDIT_FILES = {"signals.csv", "trades.csv", "rf_transfers.csv", "rebalance_events.csv"}
METRICS = ("cagr", "after_tax_cagr", "max_drawdown", "sharpe", "calmar", "after_tax_terminal_wealth",
           "pre_terminal_nav", "trade_count", "terminal_trade_count", "turnover_annualized",
           "after_tax_max_drawdown", "after_tax_sharpe", "after_tax_calmar", "final_wealth_pre_tax",
           "volatility", "after_tax_volatility", "sortino", "after_tax_sortino", "turnover",
           "real_cagr", "after_tax_real_cagr", "total_tax_paid")
CURATED = {
    "G_no_btc_active_2018_2026_CONTROL": "G", "FIXED_A_defensive_BTC05": "A05",
    "FIXED_A_defensive_BTC10": "A10", "H_no_btc_active_2018_2026_CONTROL": "H",
    "FIXED_C_moderate_BTC15": "C15", "FIXED_C_moderate_BTC20": "C20",
    "WF_C_moderate_active_5Y_DD25": "C-WF 5Y DD25", "FIXED_E_reference_BTC20": "E20",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]


def number(value):
    if value in ("", None):
        return None
    n = float(value)
    return n if math.isfinite(n) else None


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def allocation_history(path):
    dates, changes = [], []
    for row in read_rows(path):
        weights = [number(row.get("target_" + a)) for a in SLEEVES]
        dates.append(row["week_key"])
        if not changes or changes[-1]["weights"] != weights:
            changes.append({"week": row["week_key"], "weights": weights})
    return digest(dates), changes


def family_name(name, allocation, experiment):
    for fragment, family in [("A_defensive", "A defensywny"), ("B_defensive", "B defensywny"),
                             ("C_moderate", "C umiarkowany"), ("D_moderate", "D umiarkowany"),
                             ("E_reference", "E referencyjny"), ("F_aggressive", "F agresywny"),
                             ("G_no_btc", "G bez BTC"), ("H_no_btc", "H bez BTC"), ("G_max_cagr", "G max CAGR")]:
        if fragment in name:
            return family
    for asset, label in zip(ASSETS, ("Akcje", "Złoto", "BTC")):
        if allocation.get(asset) == 1:
            return label
    return experiment


def btc_scenario(sources, weights):
    if weights == [0.0]:
        return "Bez BTC"
    btc = next((s for s in sources if s.get("role") == "btc"), {})
    filename = Path(btc.get("path") or "").name
    if filename.startswith(("BTC_REAL_", "BTC_weekly_")):
        return "Historyczny BTC"
    return filename.split("_weekly")[0] if filename else None


def record(root, path, row, line, config, manifest, evidence, dates_key, changes):
    source = path.parent.relative_to(root)
    experiment = source.parts[0] if source.parts else root.name
    grid = path.name == "grid_results.csv"
    name = row.get("run_name") or path.parent.name
    walk_forward = row.get("optimization_mode") == "walk-forward"
    dynamic = walk_forward or (not grid and len(changes) > 1)
    allocation = {a: number(row.get("target_" + a, row.get("weight_" + a))) for a in SLEEVES}
    weights = {a: sorted({c["weights"][i] for c in changes if c["weights"][i] is not None})
               if dynamic else ([] if allocation[a] is None else [allocation[a]]) for i, a in enumerate(SLEEVES)}
    signals = {a: {k.removeprefix(f"signal_{a}_"): v for k, v in row.items()
                   if k.startswith(f"signal_{a}_") and v} for a in ASSETS}
    funded = [a for a in ASSETS if any(weights[a])]
    sales = [number(signals[a].get("sell_fraction")) for a in funded]
    mode = None
    if sales and None not in sales:
        if any(sales):
            mode = "active"
        elif all(signals[a].get("risk_off_action") == "sell_fraction_current" for a in funded):
            mode = "passive"
    sources = manifest.get("sources", [])
    source_keys = sorted((s["role"], s.get("sha256"), s.get("adapter"),
                          digest([s.get("components"), s.get("segments"), s.get("transformations")])) for s in sources)
    scenario = btc_scenario(sources, weights["btc"])
    start, end = row.get("effective_first_week"), row.get("effective_last_week")
    period = f"{start} — {end}" if start and end else None
    cost = [number(row.get(k)) for k in ("transaction_cost_bps", "slippage_bps")]
    band = [row.get("rebalance_mode"), number(row.get("rebalance_band_pp"))]
    capital = number(row.get("initial_capital"))
    tax = row.get("tax_profile")
    optimizer = config.get("optimizer") if walk_forward else None
    currency = config.get("portfolio", {}).get("currency")
    roles = {s.get("role") for s in sources}
    required = {role for a in funded for role in (("stocks_price", "stocks_return") if a == "stocks" else (a,))}
    verified_weights = (grid or dynamic or not changes or all(actual == allocation[a] or
                        (actual is None and allocation[a] == 0) for a, actual in zip(SLEEVES, changes[0]["weights"])))
    applied_tax = {k: v for k, v in row.items() if k.startswith("applied_") and v}
    context = [period, row.get("inception_date"), row.get("weeks"), capital, currency, scenario, source_keys,
               config.get("calendar"), cost, tax, config.get("tax"), applied_tax, row.get("pre_tax_method")]
    complete = (period and capital and currency and tax and config.get("tax") and config.get("calendar")
                and row.get("inception_date") and scenario and source_keys and all(s[1] and s[2] for s in source_keys)
                and required <= roles and verified_weights and None not in cost and band[0] and (band[0] != "band" or band[1] is not None)
                and row.get("weekly_path_start_nav") and row.get("weeks") and all(weights.values()) and mode)
    strategy = [allocation, optimizer, dynamic, signals, band, cost, tax, config.get("tax"), mode]
    # Matching uses effective inputs and the complete weekly target path for walk-forward portfolios.
    match = digest([context, band, allocation, dynamic, changes if dynamic else None, optimizer,
                    row.get("weekly_path_start_nav")]) if complete and (not dynamic or changes) else None
    detail = "summary"
    if not grid and WEEKLY_FILES <= evidence:
        detail = "full" if AUDIT_FILES <= evidence else "partial"
    metrics = {k: number(row.get(k)) for k in METRICS}
    identifier = digest([str(source), path.name, line])
    return dict(id=identifier, name=name, experiment=experiment, source=str(source), file=path.name,
                row=line, grid_index=row.get("grid_index"), grid_status=row.get("status"), eligible=row.get("eligible"),
                family=family_name(name, allocation, experiment), allocation=allocation, weights=weights,
                changes=changes if dynamic else [], signals=signals, rebalance=band, period=period,
                requested=[row.get("requested_start"), row.get("requested_end")], scenario=scenario,
                tax=tax, costs=cost, capital=capital, currency=currency, mode=mode, dynamic=dynamic,
                allocation_mode=("walk-forward" if walk_forward else "dynamic" if dynamic else
                                 "fixed" if all(weights.values()) else None),
                optimizer=optimizer, sources=[{k: s.get(k) for k in ("role", "path", "sha256", "adapter")}
                                              for s in sources], tax_settings=config.get("tax"), metrics=metrics,
                detail=detail, evidence=sorted(evidence), strategy=digest(strategy),
                curated=CURATED.get(name) if not grid else None, cohort=digest(context) if complete else identifier, match=match,
                dates_key=None if grid else dates_key,
                equivalent=digest([strategy, context, changes if dynamic else None, metrics]) if complete else identifier,
                benchmark=None, page=None, reported={k: v for k, v in row.items() if v != ""})


def discover(root, diagnostics=None):
    root = Path(root)
    records = []
    directories = sorted({p.parent for filename in ("summary.csv", "grid_results.csv") for p in root.rglob(filename)})
    for directory in directories:
        try:
            records.extend(list(directory_records(root, directory)))
        except (OSError, ValueError, TypeError, KeyError, IndexError, yaml.YAMLError) as exc:
            if diagnostics is None:
                raise
            diagnostics.append(f"{directory.relative_to(root)}: {exc}")
    return records


def directory_records(root, directory):
    evidence = {p.name for p in directory.iterdir() if p.is_file()}
    config = yaml.safe_load((directory / "config_resolved.yaml").read_text()) if "config_resolved.yaml" in evidence else {}
    manifest = json.loads((directory / "data_manifest.json").read_text()) if "data_manifest.json" in evidence else {}
    dates_key, changes = (allocation_history(directory / "weekly_portfolio.csv")
                          if "weekly_portfolio.csv" in evidence else (None, []))
    def metadata(name):
        return json.loads((directory / name).read_text()) if name in evidence else {}

    scan = metadata("scan_manifest.json")
    optimization = metadata("walk_forward_manifest.json") or metadata("optimizer_manifest.json")
    windows = read_rows(directory / "walk_forward_results.csv") if "walk_forward_results.csv" in evidence else []
    selected = {(r["window_id"], r["grid_index"]): r for r in read_rows(directory / "training_grid_results.csv")
                if r.get("selected") == "true"} if "training_grid_results.csv" in evidence else {}
    for filename in ("summary.csv", "grid_results.csv"):
        if filename not in evidence:
            continue
        for line, row in enumerate(read_rows(directory / filename), 2):
            item = record(root, directory / filename, row, line, config, manifest, evidence, dates_key, changes)
            item["rules"] = strategy_rules(item, row, config, scan, optimization, windows, selected)
            yield item


def match_benchmarks(records):
    passive = defaultdict(list)
    for r in records:
        if r["match"] and r["mode"] == "passive":
            passive[r["match"]].append(r)
    for r in records:
        r["benchmark"] = None
        matches = passive.get(r["match"], []) if r["mode"] == "active" else []
        matches = [p for p in matches if not (p["dates_key"] and r["dates_key"])
                   or p["dates_key"] == r["dates_key"]]
        if matches:
            best = min(matches, key=lambda p: (p["detail"] == "summary", p["detail"] != "full",
                                               p["experiment"] != r["experiment"], p["id"]))
            r["benchmark"] = best["id"]
