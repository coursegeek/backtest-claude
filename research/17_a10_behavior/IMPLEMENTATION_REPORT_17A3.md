# Research 17A.3 — Custom groups, comparison axes and metric basis

Open [the Strategy Research Explorer](outputs/explorer/index.html) directly in Chromium. A new browser profile starts with the eight main strategies, net performance metrics and automatically fitted comparison charts.

## Saved groups

*Zapisz zaznaczone jako grupę* saves the checked inventory rows, including selections hidden by filters. The interface shows the total, visible and hidden counts before saving. *Zarządzaj grupami* supports empty groups, renaming, duplication, searchable membership editing, removal and deletion. The two built-in scopes remain protected. Multiple groups can contain the same record.

Selecting a custom scope checks its visible members. An unchecked result stays out of the comparison while filtering or sorting that group. Re-entering the group starts a fresh comparison selection. Saving membership and selecting points for a chart are separate operations. A group can span different periods or scenarios. Each chart still uses a single compatible cohort.

### Storage and transfer format

The overview stores groups and preferences in browser localStorage under a namespace derived from the explorer index path. The key prefix is `backtest.strategy-explorer.v1:<index pathname>:`. Separate entries hold `groups`, `scope`, `scale`, `axes` and `basis`. The two metric bases have independent manual axis settings. Temporary chart checkboxes are session UI state.

*Eksportuj grupy* downloads UTF-8 JSON. This example uses the existing A05 and A10 inventory IDs.

```json
{
  "version": 1,
  "groups": [
    {
      "id": "38a0ea4a-07b0-4ee3-8fe1-57658bba4ef9",
      "name": "Porównanie A05 i A10",
      "members": ["122b007a79d7171391de982e", "c90658ee66153862120315c5"]
    }
  ]
}
```

*Importuj grupy* reads a local file, validates the entire document and replaces the saved list after confirmation when groups already exist. Group IDs must be unique UUIDs. Names must be nonempty and unique after trimming, Unicode normalization and case-insensitive comparison using the Polish locale. Built-in scope names are reserved. Each member is a unique 24-character lowercase hexadecimal inventory ID within its group. An invalid document leaves the existing list intact. Imported names render as text.

Missing inventory IDs survive import and regeneration, appear in a warning and remain in subsequent exports. The membership editor also lists them. A record that becomes available again resolves by its original ID. No custom group is embedded at build time.

## Comparison charts

| Mode | Behavior |
| --- | --- |
| Automatyczna | Scatter and point charts fit the selected cohort’s finite observations, with an 8% margin on each side of a varying range and padding for a constant series. The scatter fits both numerical axes. |
| Od zera | The range includes zero and all finite observations. Sharpe, Calmar and final wealth use bars with a zero baseline. Return versus drawdown remains a scatter plot. |
| Ręczna | Each numerical axis accepts a minimum and maximum. Enter percentages in percentage units, such as `14,5` for 14.5%. A blank pair uses automatic bounds. Invalid pairs keep the last applied limits. |

Scope, filters, selected rows, cohort and basis all update the plots. Empty charts show an explicit no-data message. Missing and non-finite observations are counted for each affected chart. A manual range can clip points, and the warning gives the excluded count for each chart. The underlying valid records and clickable inventory IDs stay in the trace. *Przywróć skalę automatyczną* clears the current basis’s manual bounds. These controls affect the overview comparisons.

## Metric semantics

| Measure | Netto | Przed podatkiem |
| --- | --- | --- |
| CAGR | `after_tax_cagr` | `cagr` |
| Maximum drawdown | `after_tax_max_drawdown` | `max_drawdown` |
| Sharpe | `after_tax_sharpe` | `sharpe` |
| Calmar | `after_tax_calmar` | `calmar` |
| Final wealth | `after_tax_terminal_wealth` | `final_wealth_pre_tax` |

The selected basis applies to table values, numeric sorting, chart values and labels, metrics-only inspection, and active/passive summaries. Detailed dashboards allow switching bases, including runs without a passive counterpart. Relative links carry the selected basis between the overview and dashboards. A missing value stays missing.

Weekly NAV, its drawdown and the relative weekly chart continue to use the recorded weekly path. Relative NAV is `100 × (active weekly NAV / passive weekly NAV − 1)` on shared dates. The weekly closing NAV remains separately labeled alongside final wealth.

### A10 reference

| Measure | Active | Passive | Difference or reduction |
| --- | ---: | ---: | ---: |
| Net CAGR | 14.07445% | 13.65117% | +0.42328 pp |
| Net maximum drawdown | 20.86561% | 32.98801% | 12.12240 pp reduction, or 36.74791% relative |
| After-tax terminal wealth | PLN 3,097,589.94 | PLN 3,000,280.41 | +PLN 97,309.53 |
| Pre-tax CAGR | 16.15817% | 15.96009% | +0.19807 pp |
| Pre-tax maximum drawdown | 20.39696% | 32.82218% | 12.42522 pp reduction |
| Pre-tax final wealth | PLN 3,618,446.14 | PLN 3,565,810.05 | +PLN 52,636.10 |
| Reported final weekly NAV | PLN 3,382,761.39 | PLN 3,420,036.99 | −PLN 37,275.61 |

## Changed files

| Files | Change |
| --- | --- |
| [overview.html](overview.html), [overview.js](overview.js) | Group and preference controls, selection behavior, reactive columns, sorting and inspector |
| [strategy_groups.js](strategy_groups.js) | Group management, membership editor, validation, JSON import/export and missing-ID reporting |
| [comparison_axes.js](comparison_axes.js) | Chart types, fitted and manual axis ranges, axis validation, tooltips and clipping feedback |
| [metrics.js](metrics.js) | Shared metric mapping, browser preference access and performance tables |
| [build_explorer.py](build_explorer.py), [plot_behavior.py](plot_behavior.py) | Packaging of shared assets and calculation of both sets of reported comparison metrics |
| [navigation.js](navigation.js), [dashboard.js](dashboard.js), [dashboard_template.html](dashboard_template.html), [standalone HTML](outputs/dashboard.html) | Basis-aware navigation, detailed metrics and weekly NAV labels |
| [test_custom_groups_browser.py](tests/test_custom_groups_browser.py), [test_explorer_browser.py](tests/test_explorer_browser.py), [test_research_inventory.py](tests/test_research_inventory.py) | Offline UI, persistent profile, chart, navigation and A10 numerical regressions |
| [README.md](README.md), [this report](IMPLEMENTATION_REPORT_17A3.md) | Opening, use, regeneration and verification |

## Verification

The full explorer was regenerated with 522 inventory records, 106 full dashboards, 65 weekly-only dashboards and 351 metrics-only results. The inventory ID generator, compatibility cohorts and benchmark matcher are unchanged. The regenerated standalone A10 [transaction CSV](outputs/transaction_events.csv), [rebalance CSV](outputs/rebalance_details.csv) and [analysis JSON](outputs/analysis_summary.json) were compared with commit `97b951a1fa4cde2746a940792b165a3016bc25da`. All three matched byte for byte.

**46 tests passed** in the full research dashboard and explorer suite. All existing regression cases ran, including the 17A.2 pre-tax sorting and zero-based bar checks with those modes explicitly selected. New cases cover the A10 net reference, group lifecycle and transfer, preference validation, unavailable storage, and the basis and axis controls.

Chromium **156.0.8078.73** opened the generated HTML through `file://` with networking disabled. At **1366 × 900** and **390 × 900**, the tests verified point and bar navigation, cohort isolation, numeric sorting on both bases, automatic and manual bounds, clipped and missing counts, metrics-only inspection, dashboard navigation and an unchanged relative NAV series when switching bases. The tests exercised empty, single, constant, negative, nearly identical, very large and non-finite chart inputs. Screenshots of the scatter plot, wealth plot and group dialog were inspected, and the page fit both viewport widths. The browser cases recorded **zero JavaScript errors and zero external requests**.

A separate persistent Chromium profile tested group creation, renaming, editing, overlap, duplication, deletion, hidden selections and export/import round trips. After the browser closed, a test bundle was regenerated at the same path from saved evidence with one member run withheld. Reopening the profile restored the custom scope, basis, manual scale and bounds, reported the absent member and retained its original ID. Invalid imports preserved existing data. Storage-denied and invalid-preference cases verified in-memory operation, export and fallback defaults.

## Opening and regeneration

From the repository root, using the existing dashboard Python environment:

```sh
python research/17_a10_behavior/build_explorer.py
```

Open [outputs/explorer/index.html](outputs/explorer/index.html). The generated bundle is ignored by Git. The [README](README.md) includes the standalone A10 CLI and dependency instructions. To run the regression suite with Python Playwright and system Chromium installed:

```sh
DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests
```

## Limitations and deviations

Browser verification covers Chromium. Persistence for local files depends on browser policy, profile and file location. If storage is unavailable or full, changes remain usable in the current page and a Polish status message directs the user to JSON export. Export is the portable backup for groups. Preferences and temporary chart selections are outside the group-file format. No known deviations from the 17A.3 specification were identified.
