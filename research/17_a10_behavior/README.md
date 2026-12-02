# Research 17A.2 · Strategy research explorer

Open [the research overview](outputs/explorer/index.html) in Chromium. It starts with G, A05, A10, H, C15, C20, C-WF 5Y DD25 and E20. Select *Wszystkie wyniki* to browse all 522 saved results. The [standalone A10 dashboard](outputs/dashboard.html) can still be copied and opened as one file.

## Generate the research explorer

From the repository root, using Python 3.10+ and the dashboard requirements:

```sh
python -m pip install -r research/17_a10_behavior/requirements.txt
python research/17_a10_behavior/build_explorer.py
```

Open `research/17_a10_behavior/outputs/explorer/index.html` directly from disk. To move it, copy the entire `explorer/` directory, including `assets/` and `runs/`. The generated bundle is ignored by Git. A fresh checkout needs one local build. Use `--research-dir` to change the source tree and `--output-dir` for another bundle location. Generation reads saved results and embeds compressed plot data with a shared local copy of Plotly. Chromium decompresses each page in memory without an HTTP server.

### Find and compare strategies

- Filter by experiment, family, exact historical period, BTC scenario, active/passive status, allocation mode or individual target weights. For walk-forward runs the weight filters use the values actually observed in weekly records.
- Click a column heading to sort, then click again to reverse the order. The table keeps periods, market inputs, capital, costs and taxes in separate comparison groups. Zero-BTC controls form their own group. Missing values appear as an em dash.
- Check rows to compare them. Select a group for the return/drawdown scatter and the Sharpe, Calmar and settled-wealth charts. Clicking a point, bar or strategy opens its saved result. Full dashboards include the audit panels. Weekly-only dashboards show NAV, drawdown and composition. A grid or summary-only row opens its metrics, source directory, CSV row and evidence list.
- On a dashboard, *Strategia*, *Scenariusz* and *Okres historyczny* navigate existing combinations. *Zapis źródłowy* distinguishes equivalent records with different provenance. The chosen date window carries over if it fits the destination. Otherwise the destination opens at its full range. The selectors also carry scale, cursor, automatic Y-axis and marker preferences. *Powrót do wszystkich strategii* opens the index.
- Expand *Porównanie z portfelem pasywnym* for reported CAGR and maximum drawdown, drawdown reduction, the difference in weekly closing NAV and the difference in after-tax settlement. The relative chart shows `100 × (active NAV / passive NAV − 1)` on shared weekly dates. Grid rows with a verified counterpart support a metrics comparison only.
- [inventory.json](outputs/explorer/inventory.json) retains one ID per source CSV row, the source-relative directory, recorded fields, available files, settings, matching record IDs and conservative equivalence groups. Grid rows carry their own settings and metrics. The experiment’s files are listed separately from evidence attributable to the row.

## Generate the standalone dashboard

From the repository root, using Python 3.10+ in a virtual environment:

```sh
python -m pip install -r research/17_a10_behavior/requirements.txt
python research/17_a10_behavior/plot_behavior.py \
  --run-dir research/15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10 \
  --benchmark-dir research/13_btc_return_scenarios/runs/20261130T183252_A_defensive_passive_2018_2026_BTC100 \
  --output-dir research/17_a10_behavior/outputs
python -m pytest -q research/17_a10_behavior/tests
```

Omit `--benchmark-dir` to analyze one run. The tool reads completed V2 runs with weekly records and audit logs. An explicit passive comparison is checked against the saved configuration, summary and data manifest. All writes go to the requested output directory. Running the command again replaces the generated files of the same name.

The initial NAV point uses `summary.csv` fields `inception_date` and `weekly_path_start_nav`. Hide it with `--no-inception`. Drawdown always includes initial NAV when computing the running maximum. To export the performance chart to `overview.png`, install a Kaleido version compatible with the installed Plotly and add `--png`. Kaleido is optional.

For the optional browser regression, install the Python `playwright` package in the test environment. Regenerate both the standalone dashboard and the explorer first, then run `DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests`. The browser cases open the saved HTML directly, with networking offline, at widths of 1366 and 390 pixels. The standalone dashboard needs only a browser. The checked-in A10 exports were regenerated with pandas 2.3.3 and Plotly 6.9.0.

## Dashboard controls

- **Zakres wykresów** sets the calendar window for all available charts, including collapsed panels. Drag horizontally on a plot, enter two dates and choose *Zastosuj*, or select a calendar year. *Ostatni rok*, *Ostatnie 3 lata* and *Ostatnie 5 lat* end on the final portfolio observation (31 July 2026 for A10). *Pełny okres* or a double-click on a plot restores the full data range, including the final BTC Sunday. Expand *Okresy historyczne A10* for six dated inspection windows.
- **Automatyczne skalowanie osi Y** fits NAV, drawdown and asset prices to visible observations and series. Click a line in the plot legend to toggle it. Both NAV and BTC have linear and logarithmic scales. Clearing the checkbox uses the full-history vertical range. An empty window uses full-history bounds, and a flat series gets a small margin. Composition stays at 0–100%.
- **Transakcje na wykresach** controls execution markers on NAV, the asset panels and the timeline. Red ▼ denotes an exit, green ▲ a reentry, purple ◆ a rebalance, gray ■ a payment and dark ✖ a terminal liquidation. The first three are on initially. Counts beside the controls include all trades of that category. Hollow circles mark confirmations, stars mark settled wealth, and the green and peach backgrounds indicate RISK_ON and RISK_OFF.
- **Wspólny kursor** projects the hovered calendar date onto each expanded chart. The date appears on the line. Moving outside the plotting area clears it.
- **Rozwiń wszystkie** and **Zwiń wszystkie** open or close all chart panels and the transaction register. Each panel also has its own disclosure control. The gold panel and rebalance details start collapsed.

## Reading the dashboard

- **Performance.** Solid teal shows the active portfolio and solid rust shows the passive benchmark on both NAV and drawdown charts. Weekly NAV comes from each run's own dated series. A star marks after-tax terminal wealth at the last week, outside the return and drawdown paths. Each execution marker lists every trade sharing its week and reason, with the original code and confirmation evidence. If several reasons occur in one week, separate categorical lanes below NAV retain their common execution date. The supplied passive run has the same 60/30/10 targets and zero signal sale fractions. It can still trade for rebalancing, payments and liquidation.
- **Signals.** Quotes, moving averages, bands and confirmation markers use `available_at`. Each hover retains the original `week_key`. The last BTC signal observation is available on Sunday 2026-08-02 for the portfolio week ending Friday 2026-07-31. Shading follows `effective_state` from the portfolio week key. The lower strip places booked transactions at their execution week, independently of the price axis. A linked signal quote is an observation used for the decision. Execution prices and intraday timestamps are unavailable in the trade log.
- **Gold.** Expand the gold section to inspect its nine confirmations. Its zero sale fraction produced no signal trades. The remaining gold transactions can be inspected individually.
- **Composition.** Each stacked series uses one of the seven `value_*` balances divided by `nav_end`. Click a strategic target in the legend to display it. Sleeve weights before and after a rebalance include the asset's RF reserve. For example, after the March 2026 correction the BTC sleeve target was 10%, with zero BTC market exposure.
- **Rebalancing.** Trigger and actual execution weeks come from `trigger_source_week` and `week_key`. Each card shows the recorded maximum deviation, sleeve weights, trades, RF transfers, commissions and slippage. Related trades match the execution week, weekly phase and recorded rebalance reason. Related RF transfers match the same week and phase plus that reason or its underscore-prefixed detail.
- **Explorer.** Filter by execution week, asset, side, original reason or strategy/technical classification. Technical trades include payments and liquidation. The register shows the Polish description alongside the original code. Its count, gross turnover, commissions and slippage follow the table filters independently of chart visibility. Clicking a date highlights that trade, opens NAV and centers an eight-week inspection window on its execution week.

## Sources and exports

The active run supplies `weekly_portfolio.csv`, `summary.csv`, `terminal_settlement.json`, `config_resolved.yaml`, `signals.csv`, `trades.csv`, `rebalance_events.csv` and `rf_transfers.csv`. The optional comparison uses the first four files. The engine, raw prices and strategy code are outside this tool's dependencies.

| File | Contents |
| --- | --- |
| [dashboard.html](outputs/dashboard.html) | Standalone Polish-language dashboard with linked plots, a passive comparison, rebalance details and transaction explorer |
| [transaction_events.csv](outputs/transaction_events.csv) | One row per active source trade in original order, including both phases, all original fields, event ID, description, classification and confirmation evidence |
| [rebalance_details.csv](outputs/rebalance_details.csv) | Original rebalance fields and two JSON-array columns for associated trades and RF transfers. Event IDs link to the transaction export |
| [analysis_summary.json](outputs/analysis_summary.json) | Absolute source directories, SHA-256 of the analytical source files, effective dates, strategy settings, NAV reconciliation, validation results and event counts |

The loader checks mandatory fields, weekly coverage, accounting identity, terminal values, phase counts, uniqueness of the asset/week signal key and confirmation availability at execution. It links `(asset, confirm_week)` only to a row with `confirmed_signal=true`. Header-only transaction, rebalance and transfer files represent empty logs. Unknown reasons keep their source text and receive the `unknown` classification, an explorer entry and a summary warning. The A10 reference check additionally records mismatches and makes the CLI exit nonzero after writing the diagnostic outputs. Missing columns and broken accounting or signal links stop generation.

## A10 reference

The supplied run has 448 portfolio weeks, 1,344 signal records, 28 confirmations and two rebalances. Its 30 weekly transactions comprise 10 exits, nine reentries, five rebalance trades and six payment sales. Two additional terminal liquidations are recorded on the final date. Final weekly NAV is PLN 3,382,761.39 and wealth after settlement is PLN 3,097,589.94.
