# Research 17A.2 — Strategy Research Explorer

Open the [research overview](outputs/explorer/index.html) directly in Chromium. It starts with eight main strategies and can display all 522 saved results. The [standalone A10 dashboard](outputs/dashboard.html) remains available as a single offline file.

The explorer was built from the saved evidence on branch `claude/youthful-darwin-sbyvlk`, starting at `3e389dcd907bb15d3c61725270fb4dc50a119b50`. Generation used the existing runs. The engine, historical inputs and saved backtest results were left untouched.

## Inventory and evidence

| Source or output | Count | Available evidence |
| --- | ---: | --- |
| Research experiments | 18 | Recursively discovered directories containing completed summaries or grid exports |
| Completed run summaries | 177 | One source record per summary |
| Optimization candidates | 345 | Successful rows from 96 grid exports |
| Full-detail dashboards | 106 | Weekly NAV and holdings, signal observations, transaction and rebalance evidence |
| Partial-detail dashboards | 65 | Weekly NAV, drawdown, composition and terminal settlement |
| Metrics-only results | 351 | 345 grid candidates and six completed summaries without a retained weekly dashboard path |

All 171 weekly dashboards were generated. Each inventory record retains its source directory, filename, CSV row, original reported fields, evidence filenames and a stable identifier. The inventory includes strategy settings, actual period, BTC scenario, source identities, taxes, costs and performance metrics. Conservative equivalence matching found 79 records in 34 groups. Every original record remains selectable. [Structured inventory](outputs/explorer/inventory.json)

## Overview and navigation

The Polish overview filters by experiment, family, asset weights, historical period, BTC scenario, signal activity and allocation mode. The table sorts numerical metrics within comparable groups. Checked rows drive the CAGR–drawdown scatter, Sharpe, Calmar and settled-wealth charts. Clicking a strategy, scatter point or bar opens the corresponding dashboard or its metrics and provenance.

The dashboard selectors expose existing strategy, scenario, period and source-record combinations. A date window carries over when it fits the destination. A disjoint period opens at its full range. NAV/BTC scale, transaction visibility, automatic Y-axis and cursor preferences travel in the local link. The standalone export retains its original CLI and embeds its own assets.

The G and H shortcuts use the named zero-BTC control runs. The earlier G max-CAGR experiment remains separately available. The C-WF shortcut uses the five-year training run with the DD25 constraint. Its weekly target records show 65% stocks and switches between 15% and 20% each in gold and BTC. The dashboard preserves the original boundary trades and exposes the target series in the composition legend.

| Main strategy | Saved passive counterpart |
| --- | --- |
| [G](outputs/explorer/runs/8ffd86a431a01ebc9539b823.html) | G zero-BTC passive control |
| [A05](outputs/explorer/runs/122b007a79d7171391de982e.html) | No compatible saved run |
| [A10](outputs/explorer/runs/c90658ee66153862120315c5.html) | A defensive passive, historical BTC100 |
| [H](outputs/explorer/runs/01d3862208f91828f4926b31.html) | H zero-BTC passive control |
| [C15](outputs/explorer/runs/38b5617b357b6fcbb1a2ca13.html) | C moderate passive, historical BTC100 |
| [C20](outputs/explorer/runs/643b7eccb348b89c35a5ad89.html) | No compatible saved run |
| [C-WF 5Y DD25](outputs/explorer/runs/219142825260b4a672542668.html) | No compatible saved walk-forward counterpart |
| [E20](outputs/explorer/runs/8ca26dfb3ad9afc19abffd21.html) | E reference passive, historical BTC100 |

## Passive comparisons

Both NAV and drawdown use a solid teal active line and a solid rust passive line. Matching checks target allocation, effective dates, initial capital, market-input fingerprints, BTC scenario, calendar, tax settings, costs and rebalancing. Funded sleeves must have disabled signal sale fractions in the passive run. Two retained weekly paths must have identical observation dates. Walk-forward matches additionally require the optimizer settings and the dated target schedule to agree.

| Active results with a verified counterpart | Count |
| --- | ---: |
| Full dashboards with weekly comparisons | 44 |
| Partial dashboards with weekly comparisons | 39 |
| Metrics-only results with a comparison | 241 |
| **Total** | **324** |

The summary compares the reported CAGR and maximum drawdown, gives absolute and relative drawdown reduction, and shows separate differences for weekly closing NAV and after-tax terminal wealth. The relative chart uses `100 × (active NAV / passive NAV − 1)` on shared weekly dates. For A10, the CAGR difference is **+0.20 percentage points**, the drawdown reduction is **12.43 percentage points (37.86%)**, the final weekly NAV difference is **−PLN 37,275.61**, and the terminal wealth difference is **+PLN 97,309.53**.

## Offline bundle and sizes

The overview, pages and assets use relative paths. Each dashboard embeds a compressed payload and loads one shared local Plotly library. Chromium decompresses the payload in memory. The generated bundle is ignored by Git and can be copied as a directory.

| Output | Size |
| --- | ---: |
| Complete explorer bundle | 53.03 MB |
| All 171 dashboard HTML pages combined | 41.02 MB |
| Individual dashboard HTML | 26–396 kB |
| Shared Plotly library | 4.85 MB |
| Structured inventory JSON | 5.70 MB |
| Overview HTML, including table data | 1.38 MB |
| Separate standalone A10 HTML | 5.74 MB |

Sizes use decimal units. The standalone export is outside the bundle total.

## Validation

**41 tests passed** in the dashboard and explorer suite. This includes all 21 previous tests, 18 new Python regression cases and two new browser cases. Python checks cover recursive provenance, duplicates, absent metrics, partial and grid results, twelve incompatible-benchmark conditions, sparse single-asset evidence, observed walk-forward targets, date-aligned relative NAV and settlement differences.

Chromium 156.0.8078.73 opened the reports through `file://` with networking offline at **1366 × 900** and **390 × 900**. The browser cases exercised chart-to-A10 navigation, switching among all eight main strategies, scenario switching to BTC90, period switching to a weekly-only historical run, return to the overview, numeric sorting, filtering, comparison selection and grid-row inspection. They verified range and preference preservation, solid line styling and the 448-point A10 relative chart. Both the existing standalone interactions and the new bundle passed with zero page or console errors and zero external requests. All 171 generated payloads were also decoded and checked against the recorded weekly counts. Full dashboard event counts matched weekly plus terminal trades.

The following regenerated A10 exports are byte-for-byte identical to the baseline commit.

| Export | SHA-256 |
| --- | --- |
| [Transaction events](outputs/transaction_events.csv) | `b5e1a3c2b268857aacfa5d0a173ccf78f7dc12256138ea05b4641921ae90e1db` |
| [Rebalance details](outputs/rebalance_details.csv) | `c98f089c69ae44b5be37fd95bcad80afb483c48563ec3cff1fdf340677dd3147` |
| [Analysis summary](outputs/analysis_summary.json) | `ac23e33f85e14b4dbfbdca35e94dc5357e4cb325fc2f79d4d67ece86a0b7500d` |

A10 retains 448 portfolio weeks, 1,344 signal observations, 28 confirmations, 19 linked trades, 30 weekly trades and two terminal trades. The weekly trades comprise 10 exits, nine reentries, five rebalance trades across two rebalance events, and six payment sales. Final weekly NAV is **PLN 3,382,761.39** and after-tax terminal wealth is **PLN 3,097,589.94**.

## Changed files

| Files under this research directory | Purpose |
| --- | --- |
| [research_inventory.py](research_inventory.py), [build_explorer.py](build_explorer.py) | Recursive inventory, provenance, compatibility matching and bundle generation |
| [overview.html](overview.html), [overview.js](overview.js), [navigation.js](navigation.js) | Central overview, comparison charts, strategy navigation and local payload loading |
| [behavior_data.py](behavior_data.py), [behavior_charts.py](behavior_charts.py), [plot_behavior.py](plot_behavior.py) | Reuse of the existing analysis and rendering for sparse and dynamic records, line styles and passive comparisons |
| [dashboard_template.html](dashboard_template.html), [dashboard.js](dashboard.js), [outputs/dashboard.html](outputs/dashboard.html) | Conditional panels, view preferences and regenerated standalone dashboard |
| [test_research_inventory.py](tests/test_research_inventory.py), [test_explorer_browser.py](tests/test_explorer_browser.py) | Inventory, comparison and offline browser regressions |
| [README.md](README.md), [IMPLEMENTATION_REPORT_17A2.md](IMPLEMENTATION_REPORT_17A2.md) | Usage and implementation report |
| [.gitignore](.gitignore) | Scoped LibreOffice lock-file and generated-output rules. Removed the tracked temporary file `.~lock.IMPLEMENTATION_REPORT.md#` |

## Limitations

- Grid candidates and six summary-only runs support reported metrics. Their source data cannot supply individual signal or transaction histories. A relative NAV chart requires both weekly paths.
- Comparison groups are conservative. For example, zero-BTC controls have a different market-input set from BTC-bearing runs and appear in a separate group. Equivalence groups identify matching recorded settings and metrics, and preserve distinct provenance.
- Browser verification covered Chromium. The bundle requires a browser with gzip `DecompressionStream` support. The standalone export embeds uncompressed plot data.
- Walk-forward training grids are listed as evidence of their parent experiment. The trade histories and charts for those experiments cover the saved out-of-sample portfolio path.

## Regeneration and opening

Run these commands from the repository root in a Python environment with the dashboard requirements installed.

```sh
python research/17_a10_behavior/build_explorer.py
```

Open [outputs/explorer/index.html](outputs/explorer/index.html) in Chromium. For a test run with Python Playwright and system Chromium installed:

```sh
DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests
```

The [README](README.md) includes dependency installation, alternate output directories and the standalone A10 generation command.
