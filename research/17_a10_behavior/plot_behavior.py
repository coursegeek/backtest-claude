#!/usr/bin/env python3
"""Build a standalone HTML dashboard from completed Backtest V2 runs."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import sys

from plotly.offline import get_plotlyjs
import yaml

from behavior_charts import (CATEGORIES, category, composition, label, performance, pl_number, rebalance_chart,
                             signal_panel, timeline)
from behavior_data import ASSETS, SLEEVES, analyze

HERE = Path(__file__).resolve().parent


def rebalance_cards(rows):
    cards = []
    for r in rows.itertuples():
        weights = "".join(
            f"<tr><th>{label(s)}</th><td>{pl_number(100*getattr(r, 'weight_before_'+s))}%</td>"
            f"<td>{pl_number(100*getattr(r, 'weight_after_'+s))}%</td></tr>" for s in SLEEVES)
        transactions = "".join(
            f"<li>{label(t['asset'])} · {label(t['side'])} · {pl_number(t['gross_traded_value'])} PLN "
            f"<small>{escape(t['event_id'])}</small></li>" for t in json.loads(r.related_transactions))
        transfers = "".join(
            f"<li>{label(t['source'])} → {label(t['destination'])} · {pl_number(t['amount'])} PLN</li>"
            for t in json.loads(r.related_rf_transfers))
        cards.append(f"""<article><h3>Wykonanie · {r.week_key}</h3>
          <p>Wyzwolenie: {r.trigger_source_week or '—'} · maks. odchylenie: {pl_number(r.max_deviation*100)} p.p.</p>
          <table><thead><tr><th>Część portfela</th><th>Przed</th><th>Po</th></tr></thead><tbody>{weights}</tbody></table>
          <h4>Transakcje</h4><ul>{transactions or '<li>Brak</li>'}</ul>
          <h4>Przelewy RF</h4><ul>{transfers or '<li>Brak</li>'}</ul>
          <p>Prowizje: {pl_number(r.transaction_costs)} PLN · poślizg: {pl_number(r.slippage)} PLN</p></article>""")
    return "".join(cards) or "<p>Brak korekt wag w tym okresie.</p>"


def signal_caption(p, asset):
    def parameter(name):
        return p.summary[f"signal_{asset}_{name}"]
    return (f"SMA{escape(parameter('ma'))} · próg dolny −{pl_number(100*float(parameter('threshold_off')), 1)}% "
            f"· górny +{pl_number(100*float(parameter('threshold_on')), 1)}% · "
            f"sprzedawana część pozycji {pl_number(100*float(parameter('sell_fraction')), 0)}%")


def dashboard(active, benchmark, signals, events, rebalances, summary, inception, figures):
    weeks = active.weekly.week_key
    starts = [weeks.min(), signals.available_at.min()]
    ends = [weeks.max(), signals.available_at.max()]
    for p in (active, benchmark):
        if p:
            starts.append(p.summary["inception_date"] if inception else p.weekly.week_key.min())
            ends.append(p.weekly.week_key.max())
    targets = " · ".join(f"{label(s)} {pl_number(100*float(active.weekly.iloc[0]['target_'+s]), 0)}%"
                         for s in SLEEVES if active.weekly.iloc[0]["target_"+s] != 0)
    validation = summary["validation"]
    benchmark_info = ""
    if benchmark:
        benchmark_info = (f"<small>Pasywny po rozliczeniu: {pl_number(benchmark.terminal['after_tax_terminal_wealth'])} PLN</small>")
    unknown = validation["unknown_reasons"]
    reasons = list(dict.fromkeys([*CATEGORIES, *events.reason]))
    categories = {}
    for reason in reasons:
        title, _, glyph, color, visible = category(reason)
        categories[reason] = dict(title=title, glyph=glyph, color=color, visible=visible,
                                  count=summary["event_counts"]["by_reason"].get(reason, 0))
    payload = {"range": [min(starts), max(ends)], "lastPortfolioWeek": weeks.max(),
               "categories": categories, "isA10": "a10_reference" in validation,
               "figures": {k: json.loads(fig.to_json()) for k, fig in figures.items()},
               "events": json.loads(events.to_json(orient="records"))}
    slots = {
        "NAME": "Portfel A10" if validation.get("a10_reference") else escape(active.summary["run_name"]),
        "TARGETS": targets, "DATES": f"{weeks.min()} — {weeks.max()}",
        "WEEKS": str(len(weeks)), "NAV": pl_number(active.weekly.nav_end.iloc[-1]),
        "TERMINAL": pl_number(active.terminal["after_tax_terminal_wealth"]), "BENCHMARK": benchmark_info,
        "TRADES": str(summary["event_counts"]["weekly_transactions"]), "TERMINAL_COUNT": str(summary["event_counts"]["terminal_transactions"]),
        "CARDS": rebalance_cards(rebalances), "PLOTLY": get_plotlyjs(),
        "SCRIPT": (HERE / "dashboard.js").read_text(encoding="utf-8"),
        "PAYLOAD": json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c"),
        "UNKNOWN": "<p>Nieznane powody transakcji: " + escape(", ".join(unknown)) + "</p>" if unknown else "",
        **{asset.upper(): signal_caption(active, asset) for asset in ASSETS},
    }
    template = (HERE / "dashboard_template.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: slots[m[1]], template)


def generate(run_dir, benchmark_dir, output_dir, inception=True, png=False):
    output_dir = Path(output_dir).resolve()
    for path in [run_dir, benchmark_dir]:
        if path and output_dir.is_relative_to(Path(path).resolve()):
            raise ValueError(f"Output directory overlaps source run: {path}")
    active, benchmark, signals, events, rebalances, summary = analyze(run_dir, benchmark_dir)
    nav, dd = performance(active, benchmark, events, inception)
    figures = {"nav": nav, "drawdown": dd, **{a: signal_panel(a, signals, events, active) for a in ASSETS},
               "composition": composition(active), "rebalance": rebalance_chart(rebalances), "timeline": timeline(events)}
    html = dashboard(active, benchmark, signals, events, rebalances, summary, inception, figures)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "dashboard.html").write_text(html, encoding="utf-8")
    events.to_csv(output_dir / "transaction_events.csv", index=False)
    rebalances.to_csv(output_dir / "rebalance_details.csv", index=False)
    (output_dir / "analysis_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    if png:
        nav.write_image(str(output_dir / "overview.png"), width=1400, height=550, scale=1.5)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--benchmark-dir", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--no-inception", action="store_true", help="Hide the initial NAV observation")
    parser.add_argument("--png", action="store_true", help="Also export the performance chart using Kaleido")
    args = parser.parse_args()
    try:
        summary = generate(args.run_dir, args.benchmark_dir, args.output_dir, not args.no_inception, args.png)
    except (OSError, ValueError, yaml.YAMLError, RuntimeError) as exc:
        parser.exit(1, f"Analysis failed: {exc}\n")
    if summary["validation"]["unknown_reasons"]:
        print("Unknown reasons:", summary["validation"]["unknown_reasons"], file=sys.stderr)
    if summary["validation"].get("a10_reference") == "fail":
        parser.exit(1, f"A10 reference mismatch: {summary['validation']['a10_mismatches']}\n")
    print(args.output_dir / "dashboard.html")


if __name__ == "__main__":
    main()
