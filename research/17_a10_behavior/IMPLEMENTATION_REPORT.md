# Research 17A — Dashboard usability and visual improvements

Open [dashboard.html](outputs/dashboard.html) directly in a browser with JavaScript enabled. The file embeds Plotly, the chart data and the transaction register and works offline.

The regenerated A10 transaction CSV, rebalance CSV and summary JSON match baseline commit `fd527a449fdc6a3802a4d35168eacf60d3b9ff07` byte for byte. All 32 original transaction rows retain their reasons, classifications and confirmation links. [Transaction events](outputs/transaction_events.csv) · [Rebalance details](outputs/rebalance_details.csv) · [Analysis summary](outputs/analysis_summary.json)

## Dashboard changes

- **Transaction markers.** NAV, the signal panels and the timeline use red downward triangles for signal exits, green upward triangles for reentries, purple diamonds for rebalancing, gray squares for payments and dark crosses for terminal liquidation. The strategy categories start visible. Each checkbox shows its underlying trade count. Stars independently mark after-tax terminal wealth.
- **Grouped trades.** The NAV tooltip lists every execution sharing a week and reason, including its asset, side, original reason, traded value and confirmation week where applicable. Mixed-reason weeks use separate lanes at the original date. On 23 February 2024, one rebalance diamond exposes all three executions.
- **Date ranges and scales.** Drag zoom, custom dates, individual calendar years, trailing one-, three- and five-year periods, and six optional A10 historical shortcuts synchronize the charts. Trailing periods end on the final portfolio observation, 31 July 2026. The full view includes the final BTC quote on Sunday, 2 August. Automatic Y-axis scaling uses visible observations and series for NAV, drawdown and asset prices. NAV and BTC support linear and logarithmic scales. Composition retains its 0–100% range.
- **Cursor and panels.** The optional shared cursor follows the same calendar date across charts, preserving Sunday BTC observations and the signal-state shading. Panels can be opened individually or together. Reopening a panel restores the shared date range and fits the chart to the available width.
- **Transaction explorer.** The register adds strategy and technical filters, Polish descriptions beside original reason codes, and filtered totals for trade count, gross value, commissions and slippage. Clicking a trade highlights its row and focuses an eight-week window on its execution date. The register includes trades hidden on the charts.

## Verified A10 results

| Measure | Result |
| --- | ---: |
| Portfolio weeks | 448 |
| Signal observations | 1,344 |
| Signal confirmations | 28 |
| Transactions linked to confirmations | 19 |
| Weekly transactions | 30 |
| Terminal transactions | 2 |
| Signal exits | 10 |
| Signal reentries | 9 |
| Rebalancing trades | 5 |
| Payment-related trades | 6 |
| Rebalance events | 2 |
| Final weekly NAV | PLN 3,382,761.39 |
| After-tax terminal wealth | PLN 3,097,589.94 |

## Verification and limitations

**21 tests passed**, including all 16 original tests, three new data and chart regression tests, and two offline Chromium cases. The new regression tests cover marker shapes and visibility, grouped trade IDs, mixed-reason weeks and agreement with the analytical exports.

Chromium opened the standalone HTML at **1366 × 900** and **390 × 900**. Both cases verified linked drag zoom, visible-range Y-axis scaling, Sunday cursor alignment, date presets, category controls, NAV and BTC scale switching, panel resizing, grouped hover details, table filters and totals, click-to-focus and full-range reset. Both layouts passed checks for legend clipping and tick-label overlap. The page produced zero JavaScript errors and zero external requests.

Browser verification covered Chromium only. No known deviations from the Research 17A specification were identified. The dashboard was generated from the two supplied completed runs. The work left the engine, historical inputs and backtest results untouched. All changes remained local and uncommitted.

## Changed files

| Files | Change |
| --- | --- |
| [behavior_charts.py](behavior_charts.py) | Transaction markers, grouping, hover details and chart presentation |
| [plot_behavior.py](plot_behavior.py) | Category counts, date metadata and script embedding |
| [dashboard_template.html](dashboard_template.html) and [dashboard.js](dashboard.js) | Polish controls, chart synchronization, panel layout and explorer interactions |
| [test_behavior.py](tests/test_behavior.py) and [test_dashboard_browser.py](tests/test_dashboard_browser.py) | Data, chart and offline browser regression coverage |
| [README.md](README.md) | Dashboard controls and instructions for regeneration and testing |
| [dashboard.html](outputs/dashboard.html) | Regenerated standalone dashboard |
