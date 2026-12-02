"""Profile the local input tables and compare A10 stock marks, without preparing a run."""
import csv
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]


def main():
    for path in sorted((ROOT / "input/data").glob("*.csv")):
        with path.open(newline="") as stream:
            if path.name.startswith("F-F_"):
                dates = [date.fromisoformat(r[0]) for r in csv.reader(stream)
                         if r and len(r[0]) == 8 and r[0].isdigit()]
            else:
                reader = csv.DictReader(stream)
                dates = [date.fromisoformat(r[reader.fieldnames[0]]) for r in reader]
        if path.name.startswith("CPI"):
            print(path.name, len(dates), dates[0], dates[-1], "(monthly)")
            continue
        keys = sorted({d + timedelta(days=4-d.weekday()) for d in dates})
        missing = [a + timedelta(weeks=i) for a,b in zip(keys, keys[1:])
                   for i in range(1, (b-a).days//7)]
        print(path.name, len(dates), keys[0], keys[-1], "missing:", [str(k) for k in missing])

    research = ROOT / "research"
    directories = set()
    for path in research.rglob("data_manifest.json"):
        for source in json.loads(path.read_text()).get("sources", []):
            if source.get("path"):
                directories.add(str(Path(source["path"]).parent))
    print("Recorded source directories:", *sorted(directories), sep="\n")
    fixed = research / "15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10"
    with (fixed / "weekly_normalized.csv").open() as stream:
        prices = {date.fromisoformat(r["week_key"]): float(r["value"]) for r in csv.DictReader(stream)
                  if r["role"] == "stocks_price"}
    errors = []
    with (fixed / "weekly_portfolio.csv").open() as stream:
        for r in csv.DictReader(stream):
            key = date.fromisoformat(r["week_key"])
            spx = prices[key]/prices[key-timedelta(weeks=1)] - 1
            book = float(r["return_stocks"])-float(r["dividend_return"])
            errors.append(abs(spx-book)*100)
    print(f"{len(errors)} A10 price intervals, median absolute SPX / book return difference"
          f" {median(errors):.6f} pp, maximum {max(errors):.6f} pp.")


if __name__ == "__main__":
    main()
