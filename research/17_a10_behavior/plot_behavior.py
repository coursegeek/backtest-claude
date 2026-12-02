#!/usr/bin/env python3
"""Build a standalone HTML dashboard from completed Backtest V2 runs."""
import argparse
import base64
import gzip
from html import escape
import json
import math
from pathlib import Path
import re
import sys

from plotly.offline import get_plotlyjs
import yaml

from behavior_charts import (CATEGORIES, category, composition, label, performance, pl_number, rebalance_chart,
                             relative_performance, signal_panel, timeline)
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


def comparison_stats(active, passive):
    def metric(summary, key, factor):
        value = summary.get(key)
        scaled = float(value) * factor if value not in (None, "") else None
        return scaled if scaled is not None and math.isfinite(scaled) else None

    stats = {}
    for key in ("cagr", "after_tax_cagr", "max_drawdown", "after_tax_max_drawdown", "sharpe", "after_tax_sharpe",
                "calmar", "after_tax_calmar", "pre_terminal_nav", "final_wealth_pre_tax", "after_tax_terminal_wealth"):
        factor = 100 if key.endswith(("cagr", "max_drawdown")) else 1
        left, right = metric(active, key, factor), metric(passive, key, factor)
        stats[key] = [left, right, left - right if left is not None and right is not None else None]
    for prefix in ("", "after_tax_"):
        _, right, delta = stats[prefix + "max_drawdown"]
        stats[prefix + "reduction_pp"] = -delta if delta is not None else None
        stats[prefix + "reduction_pct"] = -100 * delta / right if right and delta is not None else None
    return stats


def comparison_table(stats, name, weekly):
    if name:
        section = ('<details id="comparison" class="comparison"><summary>Porównanie z portfelem pasywnym</summary>'
                   f'<p>Portfel pasywny · {escape(name)}</p>')
    else:
        section = '<details class="comparison" id="strategyStats"><summary>Metryki strategii</summary>'
    chart = ""
    if weekly:
        chart = '<h3>Względna przewaga tygodniowego NAV</h3><div class="relative-chart" id="relative"></div>'
    elif name:
        chart = '<p>Brak obu tygodniowych ścieżek NAV do obliczenia przewagi w czasie.</p>'
    return (section + '<label>Podstawa metryk <select id="basis">'
            '<option value="net">Netto</option><option value="pre">Przed podatkiem</option></select></label>'
            '<small id="storageNote" role="status"></small><div id="benchmarkValues" class="tablebox"></div>'
            f'<script type="application/json" id="benchmarkStats">{json.dumps(stats, allow_nan=False)}</script>'
            + chart + '</details>')


def local_attribution_link(output_dir, active):
    """Optional navigation from a standalone export to its adjacent explorer."""
    for saved in sorted((output_dir / "explorer/attribution").glob("*/attribution_summary.json")):
        try:
            data = json.loads(saved.read_text())
            evidence = data["sources"][next(reversed(data["sources"]))]
            matches = ((HERE.parent / evidence["source"]).resolve() == active.source.path
                       and evidence["source_files_sha256"]["summary.csv"] == active.source.hashes["summary.csv"]
                       and re.fullmatch(r"[a-f0-9]{24}", evidence["id"]))
        except (KeyError, OSError, TypeError, ValueError):
            continue
        target = f'explorer/runs/{evidence["id"]}.html'
        if matches and (output_dir / target).is_file():
            return f'<p><a href="{target}#signal-effectiveness">Skuteczność sygnałów · otwórz w eksploratorze</a></p>'
    return ""


def render_dashboard(active, benchmark, signals, events, rebalances, summary, inception, entry=None, metrics_reference=None,
                     attribution=None, standalone_link="", availability=None):
    if entry:
        rules = entry["rules"]
    else:
        from research_inventory import directory_records
        source = active.source.path
        rules = next(r["rules"] for r in directory_records(source.parent, source) if r["file"] == "summary.csv")
    weeks = active.weekly.week_key
    starts, ends = [weeks.min()], [weeks.max()]
    if signals is not None and len(signals):
        starts.append(signals.available_at.min())
        ends.append(signals.available_at.max())
    for p in (active, benchmark):
        if p:
            starts.append(p.summary["inception_date"] if inception else p.weekly.week_key.min())
            ends.append(p.weekly.week_key.max())
    funded = [a for a in ASSETS if active.weekly["target_" + a].gt(0).any()]
    passive = (entry["mode"] == "passive" if entry else bool(funded) and all(
        active.summary.get("signal_" + a + "_sell_fraction") and float(active.summary["signal_" + a + "_sell_fraction"]) == 0
        for a in funded))
    nav, dd = performance(active, benchmark, events, inception, "Pasywny" if passive else "Aktywny")
    figures = {"nav": nav, "drawdown": dd}
    if signals is not None:
        for asset in ASSETS:
            if asset in set(signals.asset):
                lengths = {p["ma"] for p in rules["profiles"].get(asset, [])}
                length = next(iter(lengths)) if len(lengths) == 1 else None
                figures[asset] = signal_panel(asset, signals, events, f"SMA{length:g}" if length is not None else "SMA")
    figures["composition"] = composition(active)
    if events is not None:
        figures.update(rebalance=rebalance_chart(rebalances), timeline=timeline(events))
    if benchmark:
        figures["relative"] = relative_performance(active, benchmark)
    targets = " · ".join(f"{label(s)} {pl_number(100*float(active.weekly.iloc[0]['target_'+s]), 0)}%"
                         for s in SLEEVES if active.weekly.iloc[0]["target_"+s] != 0)
    if active.summary.get("optimization_mode") == "walk-forward":
        targets = "Walk-forward · zmienne wagi docelowe według zapisów tygodniowych"
    elif entry and entry["dynamic"]:
        targets = "Zmienne wagi docelowe według zapisów tygodniowych"
    validation = summary["validation"] if summary else {}
    benchmark_info = "Portfel pasywny." if passive else "Brak zgodnego portfela pasywnego do porównania."
    if benchmark:
        benchmark_info = f"Pasywny po rozliczeniu: {pl_number(benchmark.terminal['after_tax_terminal_wealth'])} PLN"
    if benchmark:
        stats = comparison_stats(active.summary, benchmark.summary)
        comparison = comparison_table(stats, benchmark.summary["run_name"], weekly=True)
    elif metrics_reference:
        benchmark_info = "Dostępne porównanie metryk zbiorczych."
        stats = comparison_stats(active.summary, metrics_reference["metrics"])
        comparison = comparison_table(stats, metrics_reference["name"], weekly=False)
    else:
        comparison = comparison_table(comparison_stats(active.summary, {}), None, weekly=False)
    unknown = validation.get("unknown_reasons", [])
    categories = {}
    if events is not None:
        for reason in dict.fromkeys([*CATEGORIES, *events.reason]):
            title, _, glyph, color, visible = category(reason)
            categories[reason] = dict(title=title, glyph=glyph, color=color, visible=visible,
                                      count=summary["event_counts"]["by_reason"].get(reason, 0))
    payload = {"range": [min(starts), max(ends)], "lastPortfolioWeek": weeks.max(),
               "categories": categories, "isA10": "a10_reference" in validation,
               "figures": {k: json.loads(fig.to_json()) for k, fig in figures.items()},
               "events": json.loads(events.to_json(orient="records")) if events is not None else []}
    attribution_html = ""
    if attribution:
        from attribution_view import attribution_panel
        attribution_figures, attribution_html = attribution_panel(attribution)
        payload["figures"].update({k: json.loads(fig.to_json()) for k, fig in attribution_figures.items()})
        payload["attribution"] = {k: attribution[0][k] for k in ("initial_nav", "metrics", "coalitions", "shapley", "versus_passive")}
        payload["attribution"]["annual"] = attribution[2]
    if availability and entry:
        from coalition_catalog import STATUS
        path = "../effectiveness.html#" + entry["id"]
        link = f'<p><a href="{path}">Dostępność wariantów i konfiguracje</a></p>'
        if attribution:
            attribution_html = attribution_html.replace("<h3>Wpływ", link+"<h3>Wpływ",1)
        else:
            verified = ", ".join(availability["available"]) or "—"
            missing = ", ".join(availability["missing"]) or "—"
            attribution_html = ('<section class="panel" id="signal-effectiveness"><h2>Skuteczność sygnałów</h2>'
                                +f'<p>{STATUS[availability["status"]]}</p><p>Potwierdzone: {verified} · Brakuje: {missing}</p>'
                                +link+'</section>')
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    library = '<script>' + get_plotlyjs() + '</script>' if not entry else '<script src="../assets/plotly.js"></script>'
    navigation = ""
    if entry:
        encoded = base64.b64encode(gzip.compress(encoded.encode(), mtime=0)).decode()
        navigation = ('<section class="switcher" id="switcher" data-run="' + entry["id"] + '">'
                      '<a href="../index.html">Powrót do wszystkich strategii</a><div class="toolbar">'
                      '<label>Strategia<select id="strategy"></select></label>'
                      '<label>Scenariusz<select id="scenario"></select></label>'
                      '<label>Okres historyczny<select id="period"></select></label>'
                      '<label>Zapis źródłowy<select id="variant"></select></label></div></section>')
    slots = {
        "NAME": escape(entry["curated"] or entry["name"]) if entry else ("Portfel A10" if validation.get("a10_reference") else escape(active.summary["run_name"])),
        "TARGETS": targets, "DATES": f"{weeks.min()} — {weeks.max()}",
        "WEEKS": str(len(weeks)), "NAV": pl_number(active.weekly.nav_end.iloc[-1]),
        "TERMINAL": pl_number(active.terminal["after_tax_terminal_wealth"]), "BENCHMARK": "<small>" + benchmark_info + "</small>",
        "TRADES": active.summary["trade_count"], "TERMINAL_COUNT": active.summary["terminal_trade_count"],
        "COMPARISON": comparison, "ATTRIBUTION": attribution_html, "STANDALONE_LINK": standalone_link,
        "ATTRIBUTION_LINK": '<a href="#signal-effectiveness">Skuteczność sygnałów</a>' if attribution_html else "",
        "EXECUTIONS": ("Symbole grupują wykonania według tygodnia i powodu." if events is not None else
                       "Zachowano ścieżkę tygodniową. Brak pełnych dzienników sygnałów i transakcji."),
        "CARDS": rebalance_cards(rebalances) if rebalances is not None else "", "LIBRARY": library,
        "NAVIGATION": navigation, "SCRIPT_POLICY": "'self' " if entry else "",
        "RUNTIME": ('<script src="../assets/registry.js"></script><script src="../assets/navigation.js"></script>'
                    if entry else "<script>" + (HERE / "dashboard.js").read_text(encoding="utf-8") + "</script>"),
        "PAYLOAD": encoded,
        "UNKNOWN": "<p>Nieznane powody transakcji: " + escape(", ".join(unknown)) + "</p>" if unknown else "",
        "THEME_STYLE": ('<link rel="stylesheet" href="../assets/theme.css">' if entry else
                       "<style>" + (HERE / "theme.css").read_text() + "</style>"),
        "RULE_CSS": (HERE / "rules.css").read_text(),
        "RULE_DATA": json.dumps(rules, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"),
    }
    slots["RUNTIME"] = (('<script src="../assets/metrics.js"></script>' if entry else
                         '<script>' + (HERE / "metrics.js").read_text(encoding="utf-8") + '</script>') + slots["RUNTIME"])
    theme_script = ('<script src="../assets/theme.js"></script>' if entry else
                    '<script>' + (HERE / "theme.js").read_text() + '</script>')
    slots["RUNTIME"] = slots["RUNTIME"].replace("</script>", "</script>" + theme_script, 1)
    if attribution:
        slots["RUNTIME"] = '<script src="../assets/attribution.js"></script>' + slots["RUNTIME"]
    slots["RUNTIME"] += ('<script src="../assets/strategy_rules.js"></script>' if entry else
                         '<script>' + (HERE / "strategy_rules.js").read_text() + '</script>')
    template = (HERE / "dashboard_template.html").read_text(encoding="utf-8")
    sections = {*figures, *(["events"] if events is not None else [])}
    template = re.sub(r"<!-- IF (\w+) -->(.*?)<!-- END \1 -->",
                      lambda m: m[2] if m[1] in sections else "", template, flags=re.S)
    return nav, re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: slots[m[1]], template)


def generate(run_dir, benchmark_dir, output_dir, inception=True, png=False):
    output_dir = Path(output_dir).resolve()
    for path in [run_dir, benchmark_dir]:
        if path and output_dir.is_relative_to(Path(path).resolve()):
            raise ValueError(f"Output directory overlaps source run: {path}")
    if benchmark_dir:
        from research_inventory import directory_records, match_benchmarks
        pair = []
        for directory in (run_dir, benchmark_dir):
            path = Path(directory).resolve()
            record = next((r for r in directory_records(path.parent, path) if r["file"] == "summary.csv"), None)
            if record is None:
                raise ValueError(f"Missing summary.csv in {path}")
            pair.append(record)
        match_benchmarks(pair)
        if pair[0]["benchmark"] != pair[1]["id"] or pair[1]["detail"] == "summary":
            raise ValueError("Incompatible passive benchmark or missing evidence for a weekly comparison")
    active, benchmark, signals, events, rebalances, summary = analyze(run_dir, benchmark_dir)
    nav, html = render_dashboard(active, benchmark, signals, events, rebalances, summary, inception,
                                 standalone_link=local_attribution_link(output_dir, active))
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
