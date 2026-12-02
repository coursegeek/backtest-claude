#!/usr/bin/env python3
"""Build a relocatable file:// explorer from completed research outputs."""
import argparse
from collections import Counter, defaultdict
import json
from html import escape
from pathlib import Path
import re
import shutil

from plotly.offline import get_plotlyjs

from attribution import analyze_set, export_set
from behavior_data import analyze, load_portfolio
from plot_behavior import HERE, comparison_stats, render_dashboard
from research_inventory import CURATED, discover, match_benchmarks


def packed(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def build(root, output):
    root, output = Path(root).resolve(), Path(output).resolve()
    records = discover(root)
    if any(output.is_relative_to(root / r["source"]) for r in records):
        raise ValueError("Bundle output overlaps a source run")
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Duplicate inventory identifier")
    match_benchmarks(records)
    by_id = {r["id"]: r for r in records}
    analyses, links = {}, []
    for definition in sorted(root.rglob("attribution_set.json")):
        spec = json.loads(definition.read_text())
        if not re.fullmatch(r"[a-z0-9_-]+", spec["id"]):
            raise ValueError(f"Invalid attribution set ID in {definition}")
        result = analyze_set(root, spec, by_id)
        result[0]["definition"] = str(definition.relative_to(root))
        target = spec["variants"]["SB"]["id"]
        if target in analyses or any(a[0]["set_id"] == spec["id"] for a in analyses.values()):
            raise ValueError(f"Duplicate attribution set or host dashboard: {definition}")
        analyses[target] = result
        links.append(f'<a href="runs/{target}.html#signal-effectiveness">Skuteczność sygnałów · {escape(spec["label"])}</a>')
    for analysis in analyses.values():
        export_set(output, analysis)
    assets, pages = output / "assets", output / "runs"
    assets.mkdir(parents=True, exist_ok=True)
    pages.mkdir(exist_ok=True)
    (assets / "plotly.js").write_text(get_plotlyjs(), encoding="utf-8")
    for filename in ("dashboard.js", "navigation.js", "overview.js", "metrics.js", "strategy_groups.js", "comparison_axes.js",
                     "strategy_rules.js", "rule_controls.js", "attribution.js"):
        shutil.copyfile(HERE / filename, assets / filename)
    for r in records:
        reference = by_id.get(r["benchmark"])
        if reference:
            r["comparison"] = comparison_stats(r["metrics"], reference["metrics"])
        if r["detail"] == "summary":
            continue
        path = root / r["source"]
        bench = root / reference["source"] if reference and reference["detail"] != "summary" else None
        if r["detail"] == "full":
            parts = analyze(path, bench)
        else:
            parts = (load_portfolio(path, detailed=False), load_portfolio(bench, detailed=False) if bench else None,
                     None, None, None, None)
        _, html = render_dashboard(*parts, inception=True, entry=r, metrics_reference=reference,
                                   attribution=analyses.get(r["id"]))
        r["page"] = "runs/" + r["id"] + ".html"
        (output / r["page"]).write_text(html, encoding="utf-8")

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
    registry.sort(key=lambda r: (r["label"] not in CURATED.values(), r["label"], not by_id[r["id"]]["curated"],
                                 by_id[r["id"]]["detail"] != "full", r["source"]))
    (assets / "registry.js").write_text("window.strategyPages=" + packed(registry) + ";", encoding="utf-8")
    (output / "inventory.json").write_text(packed(records) + "\n", encoding="utf-8")
    template = (HERE / "overview.html").read_text(encoding="utf-8")
    template = template.replace("{{ATTRIBUTION_LINKS}}", " ".join(links))
    (output / "index.html").write_text(template.replace("{{RULE_CSS}}", (HERE / "rules.css").read_text()).replace("{{ROWS}}", packed(overview)), encoding="utf-8")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-dir", type=Path, default=HERE.parent)
    parser.add_argument("--output-dir", type=Path, default=HERE / "outputs/explorer")
    args = parser.parse_args()
    inventory = build(args.research_dir, args.output_dir)
    print(dict(Counter(r["detail"] for r in inventory)), args.output_dir / "index.html")
