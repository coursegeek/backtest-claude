# Research 17B.1 · A10 asset-level signal effectiveness

Open [the Strategy Research Explorer](outputs/explorer/index.html) and select **Skuteczność sygnałów · A10**, or open [the analysis panel directly](outputs/explorer/runs/c90658ee66153862120315c5.html#signal-effectiveness).

Across 448 weekly observations from 5 January 2018 to 31 July 2026, enabling both A10 signal components raised after-tax CAGR by **0.423283 percentage points** and reduced maximum drawdown by **12.122403 percentage points**, a **36.75%** relative reduction. Final weekly NAV was **PLN 37,275.61 lower** than passive. After final settlement, wealth was **PLN 97,309.53 higher**. Annualized turnover increased by 53.83 percentage points and weekly trading incurred PLN 12,441.84 in additional commissions and slippage.

## Source provenance

Each portfolio had 60% stocks, 30% gold, 10% BTC and a 15-percentage-point rebalancing band. Each started with PLN 1,000,000. The [set definition](../17b1_signal_attribution/attribution_set.json) binds the source directory and stable inventory record ID. The summary row is the first data row in each file.

| Variant | Enabled sales | Record ID | Saved evidence |
| --- | --- | --- | --- |
| P | None | `b92a7df655193c5cf12e92f4` | [Passive](../13_btc_return_scenarios/runs/20261130T183252_A_defensive_passive_2018_2026_BTC100/summary.csv) |
| S | 50% of current stock position | `d774473f875605b2d2b4a670` | [Stocks only](../17b1_signal_attribution/runs/20261202T125657_A10_STOCKS_ONLY/summary.csv) |
| B | 100% of current BTC position | `e9be905813f62f77af064336` | [BTC only](../17b1_signal_attribution/runs/20261202T125657_A10_BTC_ONLY/summary.csv) |
| SB | Both | `c90658ee66153862120315c5` | [A10](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/summary.csv) |

The validator compares the complete ordered weekly calendars, effective market returns, market source manifests and hashes, normalized input bytes, signal histories, strategic weights at every week, effective signal fields, resolved configurations, taxes, initial capital, commissions and slippage. It checks the required sale fraction for every asset in every mask. Only the individual sale fractions, config filename and reporting name/directory are removed from the configuration equality check. Weekly counts and costs reconcile to actual weekly-phase trades. The opening and closing NAVs form a continuous path and the recorded terminal settlement agrees with the summary.

All four normalized-input files have SHA-256 `3ee0c591e3b8ab1f93e0c05854748122dce004fd9beb66a5cb8d72cd7bd4abd8`. All four signal histories also match byte for byte. The three recorded commits differ. Git tree inspection showed the same `work/src` tree `edf9aa50eb57432cf3d19ea1836b40d54693a7af` and `work/backtest.py` blob `c83fb5252235f553b46923a1733b6e976275086e` at each revision. The set pins these reviewed revisions. Regeneration checks the recorded commit, clean working-tree flag and specification version 3.1. The [JSON export](outputs/explorer/attribution/a10/attribution_summary.json) records the manifest revisions, source paths, record IDs, file hashes, formulas, units and compatibility checks.

## Historical comparison

| Variant | Net CAGR | Max drawdown | Net Sharpe | Net Calmar | Final weekly NAV (PLN) | After-tax terminal wealth (PLN) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P | 13.651170% | 32.988008% | 0.803184 | 0.413822 | 3,420,036.99 | 3,000,280.41 |
| S | 12.725001% | 28.964976% | 0.801498 | 0.439324 | 3,056,565.79 | 2,796,725.29 |
| B | 14.628250% | 24.907621% | 0.904005 | 0.587300 | 3,650,123.28 | 3,229,109.19 |
| SB | 14.074453% | 20.865606% | 0.942640 | 0.674529 | 3,382,761.39 | 3,097,589.94 |

| Variant | Weekly trades | Annualized turnover | Commissions (PLN) | Slippage (PLN) | Combined (PLN) | Final NAV vs P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P | 9 | 5.95% | 931.61 | 465.80 | 1,397.41 | 0.00% |
| S | 30 | 46.79% | 6,938.66 | 3,469.33 | 10,407.99 | −10.63% |
| B | 13 | 11.79% | 1,926.85 | 963.43 | 2,890.28 | +6.73% |
| SB | 30 | 59.78% | 9,226.17 | 4,613.08 | 13,839.25 | −1.09% |

CAGR, drawdown, Sharpe, Calmar and terminal wealth use the reported after-tax fields. Weekly NAV represents the booked path. Operational costs include commissions and slippage on weekly trades. The separate terminal wealth measure includes final settlement. Combined costs and all differences use unrounded source values.

## Attribution and interaction

For scalar utility V, the stock contribution is `((S − P) + (SB − B)) / 2` and the BTC contribution is `((B − P) + (SB − S)) / 2`. Their sum is `SB − P`. Interaction is `SB − S − B + P`. Each component receives half of that interaction. Drawdown utility is the negative of maximum drawdown, so a gain means improved protection.

| Utility | Stocks | BTC | SB − P | Interaction |
| --- | ---: | ---: | ---: | ---: |
| Net CAGR (pp) | −0.739983 | +1.163266 | +0.423283 | +0.372373 |
| Drawdown protection (pp) | +4.032524 | +8.089879 | +12.122403 | +0.018983 |
| Net Sharpe | +0.018475 | +0.120981 | +0.139456 | +0.040321 |
| Net Calmar | +0.056365 | +0.204342 | +0.260707 | +0.061727 |
| After-tax terminal wealth (PLN) | −167,537.18 | +264,846.72 | +97,309.53 | +72,035.87 |
| Final weekly NAV (PLN) | −315,416.55 | +278,140.94 | −37,275.61 | +96,109.31 |

The calculation reconciles before display rounding for every scalar and all 448 weekly NAV observations. The stock and BTC components act inside the same portfolio rules, including rebalancing and taxes. The allocation describes these four historical simulations. Gold’s signal-driven sale was inactive in all four, so there is no gold-on comparison.

## Reading historical periods

Each weekly relative NAV point is `100 × (NAV_variant / NAV_P − 1)`. The cumulative attribution chart applies the Shapley formula to NAV **at that date**. Summing those cumulative values over weeks would double-count the effect.

For an arbitrary date selection, the explorer includes the saved weekly keys within the requested interval. Local growth is ending NAV divided by the first included week’s opening NAV. Local maximum drawdown uses that opening NAV as its first peak. For growth factors G and Gp, the difference in returns is `100 × (G − Gp)` percentage points and relative performance is `100 × (G / Gp − 1)` percent. The historical drawdown chart retains the full path’s running peak. Holdings and tax history carry through every window.

The annual CSV contains 36 year/variant records. 2018–2025 each cover all Friday observations of their calendar year. 2026 ends on 31 July and is marked partial. The three shortcuts cover February–July 2020, calendar 2022 and calendar 2023.

## Implementation and regeneration

The [validator and calculations](attribution.py) are independent of the [panel and chart construction](attribution_view.py). The [interactive period table and risk/return chart](attribution.js) use the existing dashboard date selection, zoom, shared cursor and Y-axis controls. The [explorer builder](build_explorer.py) discovers explicit definitions, validates each set before writing its analysis, and attaches the panel to its SB inventory record. The [dashboard generator](plot_behavior.py), [template](dashboard_template.html), [shared controls](dashboard.js) and [overview](overview.html) provide the entry points. All four component dashboards remain ordinary inventory records. The explorer now has 524 records, including 108 full dashboards, 65 weekly-only dashboards and 351 metrics-only records.

From the repository root, using the dashboard Python environment:

```sh
python research/17_a10_behavior/build_explorer.py
DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests
```

Open [index.html](outputs/explorer/index.html) directly in Chromium. The ignored bundle contains [attribution_summary.json](outputs/explorer/attribution/a10/attribution_summary.json), [attribution_weekly.csv](outputs/explorer/attribution/a10/attribution_weekly.csv) and [attribution_annual.csv](outputs/explorer/attribution/a10/attribution_annual.csv). Build the explorer first, then regenerate the [standalone A10 dashboard](outputs/dashboard.html) using the [README instructions](README.md) to include an optional link to the adjacent bundle.

## Verification

The full dashboard and explorer regression suite passed **74 tests**. It includes the previous 52 tests, 20 new numerical and validation cases and two new browser cases. The original 522-record inventory assertions still run on the original experiments. The inventory regression also checks the two newly supplied full runs. For all 522 prior records, the stable ID, source row, metrics, comparison cohort, strategy identifier and passive benchmark reference matched the earlier inventory.

The [numerical tests](tests/test_attribution.py) check all four independent A10 references, the six scalar reconciliation identities, the interaction term and every relative NAV and weekly Shapley sum. A constructed period with different starting balances distinguishes percentage-point return differences from relative growth and checks an early drawdown against the opening NAV. Rejection cases include missing or misbound variants, wrong sale fractions, altered calendars, market hashes, input bytes, engine versions, targets, signal settings, rebalancing, taxes, costs, slippage and capital.

The [browser tests](tests/test_attribution_browser.py) opened the local HTML in Chromium 156.0.8078.73 with networking disabled at 1366 × 900 and 390 × 900. They followed both the standalone link and the overview link, opened all four underlying dashboards, downloaded the weekly CSV and exercised the three historical shortcuts, Plotly range changes, empty windows, full-range reset, automatic Y-axis fitting, legend visibility and hover values. They compared the interactive 2023 table with the annual export. Screenshots of the summary and weekly attribution charts were inspected at both sizes. The offline checks recorded **zero JavaScript errors and zero external requests**. The pre-existing persistent-browser test verified that saved strategy groups and preferences survive a rebuild at the same path.

The A10 transaction CSV, rebalance CSV and analytical summary JSON match the baseline commit byte for byte. Historical inputs, saved backtest results and the engine were unchanged. No backtest, commit or push was performed.

## Limitations and deviations

Browser verification covers Chromium. The analysis uses weekly observations, so intraweek peaks, troughs or execution effects cannot be measured here. Switching the ordinary dashboard's performance basis leaves the attribution panel on its explicitly labeled net basis. Its four-way analysis and downloads live in the explorer bundle. Moving the standalone dashboard by itself preserves its original charts and requires the adjacent explorer folder for the attribution link.

This implementation supports explicitly defined, fixed-allocation, two-component sets with full weekly and audit evidence. A new engine revision needs a documented compatibility review. Three enabled components require eight compatible simulations and a three-player implementation. Individual signal cycles remain outside this historical portfolio-level comparison. No known deviations from the 17B.1 specification.
