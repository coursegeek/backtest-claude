# Strategy Research Explorer · Research 17B.1.3

Open [the research overview](outputs/explorer/index.html) in Chromium. On first use it shows G, A05, A10, H, C15, C20, C-WF 5Y DD25 and E20. Select *Wszystkie wyniki* to browse all 524 saved results. The [standalone A10 dashboard](outputs/dashboard.html) can still be copied and opened as one file.

## Generate the research explorer

From the repository root, using Python 3.10+ and the dashboard requirements:

```sh
python -m pip install -r research/17_a10_behavior/requirements.txt
python research/17_a10_behavior/build_explorer.py
```

Open `research/17_a10_behavior/outputs/explorer/index.html` directly from disk. To move it, copy the entire `explorer/` directory, including `assets/` and `runs/`. The generated bundle is ignored by Git. A fresh checkout needs one local build. Use `--research-dir` to change the source tree and `--output-dir` for another bundle location. Generation reads saved results and embeds compressed plot data with a shared local copy of Plotly. Chromium decompresses each page in memory without an HTTP server.

### Choose a presentation

Use **Motyw** in the header of the overview, availability page or any dashboard. *Kolorowy analityczny* is the default. *Klasyczny* restores the original colors and table-oriented view. Switching updates open charts in place and retains the selected dates, log scale, hidden series, filters and comparison cohort. Browser storage remembers the choice when available. Local page links also carry it through the current navigation. The standalone dashboard embeds both themes.

In the colorful overview, four counters describe the filtered result set. The analysis count is the number of distinct complete analysis destinations. Curated strategy cards open their ordinary dashboards. Blue, gold, orange and gray allocation segments represent stocks, gold, BTC and RF respectively. A strategy dashboard distinguishes strategic targets from positions and RF reserves at its last weekly close. Variable strategies have an explicit variable-target label.

On **Skuteczność sygnałów**, *Pełne przebiegi / wymagane* counts verified coalition masks once each. The help in the column heading explains the evidence requirement. Green identifies a complete analysis, amber identifies missing simulations and gray indicates incomplete or inapplicable evidence. The count and availability text remain visible in both themes.

In a complete analysis, the outcome cards compare the fully enabled strategy with its compatible passive variant. Relative drawdown reduction is a percentage of the passive drawdown. Absolute reduction and CAGR differences are in percentage points. Terminal wealth is measured after settlement. Use *Miara* and *Oś wartości* to compare variants with zero-based bars or fitted points. *Miara wpływu* places isolated signal effects beside their Shapley contributions on a shared zero-centered scale.

Under *Okresy historyczne*, choose *Mapa cieplna* or *Tabela*. The matrix includes the selected date range and calendar years. Choose returns, return differences, maximum drawdown or drawdown reduction. Red shading indicates losses or larger drawdowns. Each cell has a numerical value and *Pełna precyzja* displays its full recorded or calculated precision. Partial years are marked *niepełny*. Detailed tables, source dashboards and downloads remain in the attribution panel. [17B.1.3 implementation report and screenshots](IMPLEMENTATION_REPORT_17B1_3.md)

### Signal effectiveness for fixed-allocation portfolios

Open [Skuteczność sygnałów](outputs/explorer/effectiveness.html) from the overview. Search by strategy name, grid index or stable record ID. Filters cover family, calendar period, BTC scenario, allocation mode, component count and analysis availability. Select a row to inspect the strategy’s masks, source records, missing simulations and compatibility diagnostics. Each strategy dashboard and metrics-only inspection also links to its availability. The [original A10 analysis](outputs/explorer/runs/c90658ee66153862120315c5.html#signal-effectiveness) keeps its existing URL.

Each funded asset with a positive effective sale fraction and the supported action `sell_fraction_current` contributes one component. P disables all signal sales. S enables stocks, G enables gold and B enables BTC. Combined letters enable those assets together. The original positive fractions are retained. For example, A10 SB enables a 50% stock sale and a 100% BTC sale. The gold sale fraction is zero. G and H have no BTC allocation. Unknown settings appear separately. Walk-forward records remain searchable because changing a signal can change the optimizer’s future allocations.

An exact analysis needs all two, four or eight compatible audited variants for one, two or three components. Open *Otwórz analizę Shapleya* for the net metrics, weekly paths, interactive period summaries and source links. Incomplete sets list the verified and outstanding masks. Rows with matched summary evidence can show reported metrics side by side. The table counts only fully verified weekly variants toward exact attribution.

The build checks effective settings, source hashes, actual weekly calendars, normalized data, signal observations, weekly market returns, costs, settlement and the recorded engine revision. Every included clean revision must resolve locally to the reviewed Git objects for both `work/src` and `work/backtest.py`. A10 additionally pins its original source records and revision list. Different source paths or audit representations can prevent a match. See the [17B.1.2 implementation report](IMPLEMENTATION_REPORT_17B1_2.md) for the validation policy and verified results.

The analysis uses reported net metrics. Weekly NAV ends before terminal settlement. Selected-range and annual tables start at the first included week’s opening NAV. The four time-series charts follow the dashboard’s date controls. Shapley contributions average the marginal effect over all component orders. Interaction terms use inclusion–exclusion with other signals disabled. Positive drawdown protection indicates a smaller historical drawdown.

#### Prepare missing simulations

On a strategy’s availability page, copy the generator command and run it from the repository root. For example, for A05:

```sh
python research/17_a10_behavior/generate_coalitions.py --record 122b007a79d7171391de982e
```

The CLI rechecks the inventory and the effective input calendar, then writes one YAML file per missing mask and a `manifest.json` under `research/17b1_2_coalitions/configs/<record-id>/request-<masks>/`. The manifest identifies the source CSV row, original file hashes, available variants, requested masks and generated config hashes. The generator prints the engine commands for manual execution. Each config directs its run to `research/17b1_2_coalitions/runs/`. Identical requests can be repeated. Conflicting configs and existing named run directories are protected. Pass `--research-dir` to operate on an alternative research root.

With only grid or partial evidence, the request can also include the original active mask to obtain its audited reference path. Scan-point overrides and supported in-sample weight-grid candidates must agree with the archived base hash, grid definition and reported effective row. The CLI checks the prepared input fingerprint of an ordinary run against the grid fingerprint. It reports incompatible calendars, market sources and optimizer asset unions. After you complete the simulations, rerun `python research/17_a10_behavior/build_explorer.py` to discover the new records.

The bundle includes [the availability inventory](outputs/explorer/attribution_availability.json). Complete sets export `attribution_summary.json`, `attribution_weekly.csv` and `attribution_annual.csv` under `attribution/<set-id>/`. A10 retains [its summary](outputs/explorer/attribution/a10/attribution_summary.json), [weekly series](outputs/explorer/attribution/a10/attribution_weekly.csv) and [annual results](outputs/explorer/attribution/a10/attribution_annual.csv). The [17B.1 report](IMPLEMENTATION_REPORT_17B1.md) contains the original A10 reference calculations.

### Find and compare strategies

- Filter by experiment, family, exact historical period, BTC scenario, active/passive status, allocation mode or individual target weights. For walk-forward runs the weight filters use the values actually observed in weekly records.
- Click a column heading to sort, then click again to reverse the order. The table keeps periods, market inputs, capital, costs and taxes in separate comparison groups. Zero-BTC controls form their own group. Missing values appear as an em dash.
- Check rows to compare them. Select a group for the return/drawdown scatter and the Sharpe, Calmar and final-wealth charts for the selected metric basis. Clicking a point, bar or strategy opens its saved result. Full dashboards include the audit panels. Weekly-only dashboards show NAV, drawdown and composition. A grid or summary-only row opens its metrics, source directory, CSV row and evidence list.
- On a dashboard, *Strategia*, *Scenariusz* and *Okres historyczny* navigate existing combinations. *Zapis źródłowy* distinguishes equivalent records with different provenance. The chosen date window carries over if it fits the destination. Otherwise the destination opens at its full range. The selectors also carry scale, cursor, automatic Y-axis and marker preferences. *Powrót do wszystkich strategii* opens the index.
- Expand *Porównanie z portfelem pasywnym* for reported CAGR and maximum drawdown, drawdown reduction, the difference in reported weekly closing NAV, and the final wealth difference on the selected basis. The relative chart shows `100 × (active NAV / passive NAV − 1)` on shared weekly dates. Grid rows with a verified counterpart support a metrics comparison only.
- [inventory.json](outputs/explorer/inventory.json) retains one ID per source CSV row, the source-relative directory, recorded fields, available files, settings, matching record IDs and conservative equivalence groups. Grid rows carry their own settings and metrics. The experiment’s files are listed separately from evidence attributable to the row.

### Read and filter strategy rules

The line under each strategy name describes its funded assets. *Pokaż opisy strategii* toggles these lines and remembers the choice when browser storage is available. Hover over the name or focus it with the keyboard for the allocation, SMA bands, confirmation lengths, delays, sale fractions and rebalancing policy. Tap *Podgląd* on a touch screen. Escape dismisses the preview. Selecting the name still opens the result. Comparison points and bars also show rule summaries.

Open *Mechanizm działania strategii* near the top of a full or weekly-only dashboard. For a metrics-only result the rules appear directly above the source metadata. OFF and ON have separate thresholds and confirmation counts. A sale fraction applies to the held position for the recorded `sell_fraction_current` action. A zero fraction permits signal calculation without a signal sale. The planned execution week and booked trade week remain separately identified in the full audit charts.

Under *Filtry wyników → Parametry sygnałów*, choose an asset or leave *Dowolne* selected. Combine SMA length, either threshold, either confirmation count, delay and sale fraction. All chosen values must occur together for one funded asset. For walk-forward runs a single selected window must satisfy the combination. Unknown values do not match a numeric filter.

For example, choose *Wszystkie wyniki* and search for `stocks_ma30_conf1`. Its three rows use the same 30-week SMA, one observation for confirmation, one week of delay and a 100% sale. The thresholds are respectively 0%, 2% and 4%. The source grid index identifies the saved row. For walk-forward records the weekly target series supplies allocation values and window selections supply the signal settings. Numeric zero, an unknown value (*brak danych*), an inapplicable setting (*nie dotyczy*) and variation across windows have distinct presentations. See the [17A.4 implementation report](IMPLEMENTATION_REPORT_17A4.md) for source precedence and verification.

### Save a strategy group

1. Choose *Wszystkie wyniki* or another scope, filter the table and check the records to keep. *Zaznacz wszystkie widoczne* adds the displayed rows to the selection. The count shows both visible and hidden selections.
2. Choose *Zapisz zaznaczone jako grupę*, review the count and enter a unique name. *Dodaj zaznaczone do grupy* adds the same selection to an existing group. A record can belong to several groups.
3. Choose the group under *Zakres wyników*. Its visible members start checked. Unchecking a row changes the temporary comparison. *Zarządzaj grupami* lets you edit the saved membership, create an empty group, rename, duplicate or delete a group. The two built-in scopes remain available. Comparison charts always use one compatible cohort.

Custom groups use stable inventory record IDs. The browser remembers groups, scope, metric basis, comparison scale and applied manual bounds when local storage is available. Storage for local HTML files depends on the browser, profile and file location. Regenerating the same bundle at the same path can reuse that storage. Clearing browser data, moving the bundle or using another profile can make it unavailable. Use **Eksportuj grupy** for a portable JSON backup.

**Importuj grupy** opens a local JSON file. A successful import replaces the complete custom-group list after confirmation if local groups exist. Duplicate names, duplicate IDs, duplicate memberships and malformed files are rejected together. Well-formed record IDs missing from the current inventory are retained and listed in the overview. The file contains groups only. It can be restored independently of chart preferences.

### Select the metric basis and comparison axes

*Netto* is the default. *Przed podatkiem* switches CAGR, maximum drawdown, Sharpe, Calmar and final wealth together in the table, sort order, charts, metrics inspector and passive comparison. Final wealth uses the after-tax terminal settlement or the reported pre-tax final wealth, respectively. A missing metric stays blank (— in the table) and the chart reports how many selected records lack a required value. The dashboard’s historical NAV and relative weekly NAV always use the recorded weekly path.

- **Automatyczna** uses points and fits each numerical axis to the selected cohort with a margin. The scatter fits both return and drawdown.
- **Od zera** includes zero and uses bars for Sharpe, Calmar and wealth. Negative observations extend the axis below zero.
- **Ręczna** uses points. Enter a minimum and maximum for any axis and select *Zastosuj granice*. Enter percentages as displayed, for example `14,5` for 14.5%. Leave both fields empty to fit that axis automatically. The displayed warning counts observations outside the applied limits. Bounds are remembered separately for net and pre-tax views. *Przywróć skalę automatyczną* clears the current basis’s manual bounds and restores automatic scaling.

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
