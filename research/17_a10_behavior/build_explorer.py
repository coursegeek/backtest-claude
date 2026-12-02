#!/usr/bin/env python3
"""Build a relocatable file:// explorer from completed research outputs."""
import argparse
from collections import Counter, defaultdict
import json
import re
from pathlib import Path
import shutil

from plotly.offline import get_plotlyjs

from attribution import export_set
from coalition_catalog import STATUS, build_catalog
from coalition_evidence import EVIDENCE_ERRORS
from behavior_data import analyze, load_portfolio
from plot_behavior import HERE, comparison_stats, render_dashboard
from research_inventory import CURATED, discover, match_benchmarks


def packed(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def build(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    diagnostics = []
    records = discover(root, diagnostics)
    if any(output.is_relative_to(root / r["source"]) for r in records):
        raise ValueError("Bundle output overlaps a source run")
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Duplicate inventory identifier")
    match_benchmarks(records)
    by_id = {r["id"]: r for r in records}
    states, analyses, _, issues = build_catalog(root,records)
    diagnostics.extend(issues)
    assets, pages = output / "assets", output / "runs"
    assets.mkdir(parents=True, exist_ok=True)
    pages.mkdir(exist_ok=True)
    (assets / "plotly.js").write_text(get_plotlyjs(), encoding="utf-8")
    for filename in ("dashboard.js", "navigation.js", "overview.js", "metrics.js", "strategy_groups.js", "comparison_axes.js",
                     "strategy_rules.js", "rule_controls.js", "attribution.js", "effectiveness.js", "theme.js", "theme.css"):
        shutil.copyfile(HERE / filename, assets / filename)
    for r in records:
        reference = by_id.get(r["benchmark"])
        if reference:
            r["comparison"] = comparison_stats(r["metrics"], reference["metrics"])
        if r["detail"] == "summary":
            continue
        path = root / r["source"]
        bench = root / reference["source"] if reference and reference["detail"] != "summary" else None
        try:
            if r["detail"] == "full":
                parts = analyze(path, bench)
            else:
                parts = (load_portfolio(path, detailed=False), load_portfolio(bench, detailed=False) if bench else None,
                         None, None, None, None)
            _, html = render_dashboard(*parts, inception=True, entry=r, metrics_reference=reference,
                                       attribution=analyses.get(states[r["id"]].get("host")), availability=states[r["id"]])
        except EVIDENCE_ERRORS as exc:
            diagnostics.append(f"{r['source']}: {exc}")
            states[r["id"]]["warnings"].append("Błąd raportu szczegółowego: "+str(exc))
            continue
        r["page"] = "runs/" + r["id"] + ".html"
        (output / r["page"]).write_text(html, encoding="utf-8")

    current_sets = set()
    for host,analysis in analyses.items():
        if by_id[host]["page"]:
            export_set(output,analysis)
            current_sets.add(analysis[0]["set_id"])
    # Remove only obsolete files owned by this generator under the bundle.
    for saved in (output/"attribution").glob("*/attribution_summary.json"):
        if saved.parent.name not in current_sets:
            for name in ("attribution_summary.json","attribution_weekly.csv","attribution_annual.csv"):
                (saved.parent/name).unlink(missing_ok=True)
    current_pages = {r["id"] for r in records if r["page"]}
    for page in pages.glob("*.html"):
        if re.fullmatch("[a-f0-9]{24}",page.stem) and page.stem not in current_pages:
            page.unlink()

    labels, equivalents = {}, defaultdict(list)
    for r in sorted(records, key=lambda x: (not x["curated"], x["detail"] != "full", x["name"])):
        labels.setdefault(r["strategy"], r["curated"] or r["name"])
        equivalents[r["equivalent"]].append(r["id"])
    duplicate_titles = Counter(labels.values())
    registry, overview = [], []
    for r in records:
        r["equivalent_ids"] = [i for i in equivalents[r["equivalent"]] if i != r["id"]]
        label = labels[r["strategy"]]
        r["label"] = label if duplicate_titles[label] == 1 else f"{label} · {r['strategy'][:6]}"
        if r["page"]:
            registry.append({k: r[k] for k in ("id", "strategy", "label", "scenario", "period", "source")})
        overview.append({k: v for k, v in r.items() if k not in
                         {"tax_settings", "sources", "optimizer", "changes", "match", "reported"}})
        overview[-1]["analysisHost"] = states[r["id"]].get("host")
    registry.sort(key=lambda r: (r["label"] not in CURATED.values(), r["label"], not by_id[r["id"]]["curated"],
                                 by_id[r["id"]]["detail"] != "full", r["source"]))
    (assets / "registry.js").write_text("window.strategyPages=" + packed(registry) + ";", encoding="utf-8")
    (output / "inventory.json").write_text(packed(records) + "\n", encoding="utf-8")
    metric_keys = ("after_tax_cagr","after_tax_max_drawdown","after_tax_terminal_wealth")
    fields = ("id","name","curated","source","file","row","detail","family","grid_index","scenario","period","allocation","allocation_mode","page")
    rows = [{**{k:r[k] for k in fields}, **states[r["id"]],
             "metrics":{k:r["metrics"][k] for k in metric_keys},
             "n":len(states[r["id"]]["components"]) if states[r["id"]]["required"] or states[r["id"]]["status"] == "inactive" else None}
            for r in sorted(records,key=lambda item:(not item["curated"],item["name"],item["row"]))]
    for row in rows:
        if row.get("host") and not by_id[row["host"]]["page"]:
            row.update(status="invalid",host=None)
            row["warnings"].append("Brak strony raportu dla tego zestawu.")
    catalog = packed(dict(schema_version=1, statuses=STATUS, rows=rows, diagnostics=diagnostics))
    (output/"attribution_availability.json").write_text(catalog+"\n")
    (output/"effectiveness.html").write_text((HERE/"effectiveness.html").read_text().replace("{{CATALOG}}",catalog))
    template = (HERE / "overview.html").read_text(encoding="utf-8")
    template = template.replace("{{ATTRIBUTION_LINKS}}", '<a href="effectiveness.html">Skuteczność sygnałów</a>')
    (output / "index.html").write_text(template.replace("{{RULE_CSS}}", (HERE / "rules.css").read_text()).replace("{{ROWS}}", packed(overview)), encoding="utf-8")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-dir", type=Path, default=HERE.parent)
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs/explorer")
    args = parser.parse_args()
    inventory = build(args.research_dir, args.output_dir)
    print(dict(Counter(r["detail"] for r in inventory)), args.output_dir / "index.html")
