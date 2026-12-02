# Research 17B.1.3 · Colorful analytical theme

Open the [research overview](outputs/explorer/index.html), the [signal effectiveness overview](outputs/explorer/effectiveness.html), or the [A10 attribution panel](outputs/explorer/runs/c90658ee66153862120315c5.html#signal-effectiveness) directly in Chromium. The [standalone A10 dashboard](outputs/dashboard.html) contains both themes in one file.

## Presentation

| View | Colorful analytical presentation |
|---|---|
| Research overview | Four counters show visible records, checked records in view, records with dashboards and distinct complete analysis destinations. Curated cards link directly to their source dashboards. The table retains its compatible cohorts and numerical sorting. Its allocation indicators use the same palette as the cards. |
| Strategy dashboard | Strategic targets and closing positions are separately labeled. The latter use the last observation of the existing composition chart, including the individual RF sleeves. Dynamic targets are labeled as variable. NAV, drawdown, signal bands, confirmations, transactions, rule tables and the transaction register share the theme. |
| Signal availability | **Pełne przebiegi / wymagane** counts verified masks. Hover, focus or tap its heading for the documentation threshold. A fraction, status text and a compact progress bar distinguish complete analyses, missing simulations and partial evidence. Multiple equivalent runs count once per mask. |
| Attribution | Six cards show relative and absolute drawdown reduction, CAGR impact, after-tax terminal wealth impact, weekly operational cost difference and annualized turnover difference. Lower drawdown means better protection. Costs and turnover carry cautionary styling. |
| Variant and component comparisons | Six selectable measures use zero-based horizontal bars or points on a fitted axis. The isolated signal effect and Shapley contribution have separate headings and share a symmetric zero-centered domain. Signed labels and numerical values accompany color. These views use the reported coalitions for the selected strategy. |
| Time series and historical periods | The four synchronized paths precede the period results in Colorful. The heatmap offers portfolio return, difference in returns, maximum drawdown and drawdown reduction for each variant and period. The current range updates with the charts. Partial years are marked. The plain table remains available. |
| Detailed evidence | The panel ends with detailed metrics, Shapley interactions, methodology, source dashboards and the original JSON and CSV downloads. Classic opens the detailed tables and retains the previous variant cards and chart palette. |

The combined full portfolio is green. For a single-component strategy, its only active line retains its asset identity. The passive path is gray. Asset labels and coalition names accompany the colors. Transaction markers keep their original symbols. Fitted comparisons use points, while the component comparison uses diverging bars for every sign pattern. This gives gains and losses the same reference point. Absolute drawdown cells use increasing adverse shading. Relative heatmap values share a scale centered at zero. Full numerical precision is available from the cell tooltip or the precision checkbox.

## Theme architecture

The selector uses the existing guarded preference reader and writer, under the existing bundle namespace with an additional `theme` key. A valid local navigation parameter carries the choice between pages, including when storage is unavailable. Invalid or absent settings fall back to Colorful. Classic and Colorful use the same controls, event handlers, data and record IDs.

The shared [theme stylesheet](theme.css) styles the document according to its theme attribute. The [theme script](theme.js) handles preference propagation, the asset palette, allocation bars and Plotly presentation. The bundle shares both files locally. The standalone generator embeds their contents. An open dashboard updates plot styles while carrying forward visibility and axis state. A collapsed panel picks up the current theme on its next draw. Theme changes leave the existing range coordination, marker controls and cursor overlay in charge of their respective interactions.

The attribution renderer exposes previously calculated metrics, contributions, coalitions and annual rows to its browser view. The period matrix uses the same range calculation as the selected-period table. The completeness bars read the existing verified-mask list and status. Theme code does not participate in coalition discovery or compatibility checks.

## Verification

The regenerated Explorer contains 524 records and 173 strategy dashboards. The build took 44.81 seconds. All 50 analytical CSV and JSON files, including the inventory, attribution availability, all 15 sets of attribution exports and the standalone A10 analytical files, matched their pre-change SHA-256 digests byte for byte. The original A10 result still shows +0.42328 percentage points of net CAGR, a 12.12240 percentage-point reduction in maximum drawdown and PLN 97,309.53 of additional after-tax terminal wealth.

The complete Explorer and dashboard regression suite passed **97 tests in 93.92 seconds**. This includes the original regression coverage, an export-preservation test and new theme browser cases. The Classic regression still checks its original active/passive line colors. The numerical export test renders the presentation between two independent exports and checks the archived A10 weekly and annual CSV hashes.

Playwright ran against local files in Chromium **156.0.8078.73**, with networking disabled. At 1366 px and 390 px the tests exercised the default theme, both theme choices, reload persistence, navigation, coverage counts, the keyboard tooltip, chart colors, hidden series, the current zoom and log scale. They also checked all six variant metrics, fitted points, the sign of the stock Shapley contribution, drawdown heatmap direction, partial years, exact-value display and the plain-table alternative. The existing persistent-profile group test passed. A separate case denied access to local storage and followed the selected theme between local pages.

The offline theme tests recorded **zero JavaScript errors and zero external requests**. Screenshots of both themes were inspected at desktop and narrow widths. On the narrow layout the outcome cards wrap, chart legends fit within their figures and the dense period table scrolls within its container. The initial narrow-screen keyboard test exposed a tooltip that closed during focus-induced scrolling. The corrected tooltip follows its heading while focused, and the final keyboard regression passed.

### Screenshots

| View | Desktop · 1366 px | Narrow · 390 px |
|---|---|---|
| Overview, Colorful | [Desktop](outputs/explorer/screenshots/overview-colorful-1366.png) | [Narrow](outputs/explorer/screenshots/overview-colorful-390.png) |
| Overview, Classic | [Desktop](outputs/explorer/screenshots/overview-classic-1366.png) | [Narrow](outputs/explorer/screenshots/overview-classic-390.png) |
| A10 attribution, Colorful | [Desktop](outputs/explorer/screenshots/attribution-colorful-1366.png) | [Narrow](outputs/explorer/screenshots/attribution-colorful-390.png) |
| A10 attribution, Classic | [Desktop](outputs/explorer/screenshots/attribution-classic-1366.png) | [Narrow](outputs/explorer/screenshots/attribution-classic-390.png) |
| Coalition coverage, Colorful | [Desktop](outputs/explorer/screenshots/availability-colorful-1366.png) | [Narrow](outputs/explorer/screenshots/availability-colorful-390.png) |
| Period heatmap, Colorful | [Desktop](outputs/explorer/screenshots/periods-colorful-1366.png) | [Narrow](outputs/explorer/screenshots/periods-colorful-390.png) |

### Regeneration

From the repository root, using the existing dashboard Python environment:

```sh
python research/17_a10_behavior/build_explorer.py
python research/17_a10_behavior/plot_behavior.py \
  --run-dir research/15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10 \
  --benchmark-dir research/13_btc_return_scenarios/runs/20261130T183252_A_defensive_passive_2018_2026_BTC100 \
  --output-dir research/17_a10_behavior/outputs
DASHBOARD_CHROMIUM=/usr/bin/chromium \
DASHBOARD_THEME_SCREENSHOTS=research/17_a10_behavior/outputs/explorer/screenshots \
  python -m pytest -q research/17_a10_behavior/tests
```

The screenshot directory and the entire Explorer bundle are Git-ignored. The environment variable directs the browser tests to save report screenshots at the paths above.

## Limitations and implementation choices

Local storage behavior depends on the browser and file location. If unavailable, the selected theme travels through local HTML navigation. Opening a fresh, unparameterized file then uses the default. Wide analytical tables and the curated card strip scroll horizontally on narrow screens. Browser verification covers Chromium. The historical inventory has one- and two-component complete analyses. Three-component coverage uses constructed data in regression tests. No additional historical simulations were run.
