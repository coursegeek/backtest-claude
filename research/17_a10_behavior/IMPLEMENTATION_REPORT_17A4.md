# Research 17A.4 · Strategy rules and parameter transparency

Open [the Strategy Research Explorer](outputs/explorer/index.html) directly in Chromium. To inspect the reference scan, select *Wszystkie wyniki* and search for `stocks_ma30_conf1`. Its three variants differ in their thresholds.

| Source index | Stocks target | SMA | Lower / upper threshold | OFF / ON confirmations | Delay | Sale of current position | Rebalancing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| #1 | 100% | 30 weeks | 0% / 0% | 1 / 1 | 1 week | 100% | Signal-only |
| #2 | 100% | 30 weeks | 2% / 2% | 1 / 1 | 1 week | 100% | Signal-only |
| #3 | 100% | 30 weeks | 4% / 4% | 1 / 1 | 1 week | 100% | Signal-only |

The index preserves the source ordering. The thresholds agree with both the [individual rows](../07_stocks_signals/20261130T175653_stocks_ma30_conf1/grid_results.csv) and the [grid-point updates](../07_stocks_signals/20261130T175653_stocks_ma30_conf1/scan_manifest.json).

## Using the rules

- The overview shows a compact Polish subtitle for each funded asset. *Pokaż opisy strategii* remembers the visibility setting in the explorer's existing preference namespace. Hover or focus the strategy name for its allocation, signal parameters and rebalancing. On touch screens, tap *Podgląd*. The preview sits outside the scrolling results table. Escape dismisses it. Point and bar tooltips retain their metrics and include the strategy rules.
- *Mechanizm działania strategii* appears above source metadata in the metrics inspector. Full dashboards, weekly-only dashboards and the standalone A10 export have the same expandable rule section near the top. It compares parameters across assets and explains the initial state, confirmation, execution, reentry, rebalancing, costs and optimization settings where applicable.
- Under *Filtry wyników → Parametry sygnałów*, a record must satisfy every selected setting for the same funded asset. A walk-forward record must satisfy the combination in one selected window. OFF and ON have independent filters for threshold and confirmation count. A missing value cannot match a numeric filter.

## Parameter provenance

| Evidence | Use |
| --- | --- |
| Effective fields of the individual summary or grid row | Asset-specific SMA, OFF/ON thresholds and confirmations, delay, sale fraction, action, initial policy, transaction costs and rebalancing. Recorded zeroes retain their meaning. |
| Scan row, `scan_manifest.json` | Row scan type, parameter and value, plus documented updates joined by the exact source grid index. An effective signal field takes precedence over a scan override. A missing effective signal field stays unknown unless its point-specific override supplies it. |
| `config_resolved.yaml` | Saved signal frequency, initial policy and unambiguous documented RF destination. Shared SMA or thresholds cannot stand in for a missing grid-point result. |
| `optimizer_manifest.json` and weight-grid rows | Identification of the weight scan, each candidate’s own allocation, optimization objective and drawdown constraint. |
| `weekly_portfolio.csv`, walk-forward manifest, window results and selected training-grid rows | Weekly target weights, training/test/step lengths, objective and training drawdown limit. Match each test window to its chosen candidate by **both** window ID and grid index. Only funded windows contribute asset profiles. |
| Missing window evidence | Use explicitly recorded window fields where available. The window export’s abbreviated threshold and confirmation fields report the OFF side. Without evidence for the ON side it remains unknown. |

The full inventory contains 522 source records, including 106 full dashboards, 65 weekly-only dashboards and 351 metrics-only results. Its 345 grid points comprise 169 rebalancing-band points, 84 threshold points, 72 allocation points and 20 delay points. The 20 walk-forward records cover 180 window selections. Each funded asset’s signal parameters happen to stay constant across its funded windows in this collection. The explorer retains varying weekly targets and supports distinct signal profiles when the selected rows differ.

## Engine semantics and A10

The rule text follows the V2 implementation of the inclusive SMA, strict lower/upper comparisons, counter resets and state retention at both boundaries. Confirmation creates a scheduled execution for the start of week T plus the saved delay. The existing full dashboards show the scheduled week and the booked week for linked trades. A BTC Friday week key identifies an observation available at the Sunday close. [Signals](../../work/src/signals.py) · [Confirmation](../../work/src/confirmation.py) · [Scheduling](../../work/src/scheduling.py) · [Availability](../../work/src/availability.py)

For A10, stocks use SMA40 with ±2% bands and sell 50% of the existing stock position on execution. BTC uses SMA50 with ±4% bands and sells 100%. Both require one observation in each direction and have a one-week delay. Gold uses SMA50, zero-width bands, four confirmations in either direction and a zero sale fraction. Its signals can still be calculated. Sale proceeds are assigned to the asset’s dedicated RF reserve, which funds reentry. A10 targets 60% stocks, 30% gold and 10% BTC with a 15-percentage-point rebalancing band. Each target covers the asset plus its reserve. [Saved A10 result](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/summary.csv) · [Signal execution](../../work/src/engine.py) · [Rebalancing](../../work/src/rebalancing.py)

## Changed files

| Area | Files |
| --- | --- |
| Parameter extraction | [strategy_rules.py](strategy_rules.py), [research_inventory.py](research_inventory.py) |
| Overview, tooltips and filters | [overview.html](overview.html), [overview.js](overview.js), [rule_controls.js](rule_controls.js), [comparison_axes.js](comparison_axes.js) |
| Shared rule presentation and packaging | [strategy_rules.js](strategy_rules.js), [rules.css](rules.css), [build_explorer.py](build_explorer.py), [plot_behavior.py](plot_behavior.py), [behavior_charts.py](behavior_charts.py), [dashboard_template.html](dashboard_template.html), regenerated [standalone HTML](outputs/dashboard.html) |
| Verification and instructions | [source regressions](tests/test_strategy_rules.py), [browser regressions](tests/test_rules_browser.py), [README](README.md), this report |

## Verification

The regenerated inventory was compared field by field against the previous bundle with the new presentation field omitted. All 522 records and all pre-existing fields matched, including identifiers, metrics, comparisons, cohorts and equivalence groups. The regenerated standalone [transaction CSV](outputs/transaction_events.csv), [rebalance CSV](outputs/rebalance_details.csv) and [analysis JSON](outputs/analysis_summary.json) match commit `0547d32c0ce8c56044206503a9c55d3a98859be2` byte for byte. A10 retains 448 weekly observations, final weekly NAV of PLN 3,382,761.39 and after-tax terminal wealth of PLN 3,097,589.94.

**52 tests passed in 48.79 seconds** in the full dashboard and explorer suite, comprising all 46 prior cases and six new cases. The new source-level cases check the real three-point scan, A10, asymmetric thresholds and confirmation counts, partial/complete/zero sales, missing fields, point overrides and independent window selections. The missing-window fixture verifies that an unrelated grid row cannot provide an effective parameter.

Chromium 156.0.8078.73 opened the generated explorer via `file://` with networking disabled. At 1366 × 900 and 390 × 900, Playwright exercised real chart hover and click navigation, keyboard focus and Escape, the touch preview button, filter combinations, subtitle persistence and all three detail levels. The browser checks measured the preview against the viewport and verified that its element sits outside the scrolling table. The offline browser cases recorded zero JavaScript errors and zero external network requests. Screenshots were inspected at both sizes. All columns of the A10 parameter table fit the 390-pixel viewport. A focus-triggered scroll initially dismissed the preview. It now repositions with the visible anchor.

The existing persistent-profile regression regenerated a bundle at the same path and verified that the saved custom group, scope, metric basis and manual bounds survived. Its missing member retained its original ID. No change was required to the group format or storage keys.

## Limitations and deviations

Browser verification covers system Chromium, including Playwright touch emulation. Persistence depends on the local-file origin and browser profile. Grid-only results can explain a planned execution rule, but the actual trades require a saved transaction log. Zero-funded assets are excluded from signal filters. Where a destination or setting lacks evidence, the rules show *brak danych*. Wider inventories with varying signal choices are covered by constructed regression cases because the saved walk-forward records vary their weights while retaining their asset-level signal settings. No known specification deviations.

## Opening and regeneration

From the repository root, with the [dashboard requirements](requirements.txt) installed:

```sh
python research/17_a10_behavior/build_explorer.py
DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests
```

Open [outputs/explorer/index.html](outputs/explorer/index.html). To move the explorer, copy the complete generated folder. The bundle stays ignored by Git. The [README](README.md) includes the command to regenerate the single-file [A10 dashboard](outputs/dashboard.html). Only saved research outputs were read. No backtest, signal attribution, commit or push was performed.
