# Research 17B.1.2 · Universal signal effectiveness analysis

Open [Skuteczność sygnałów](outputs/explorer/effectiveness.html) in Chromium to select a strategy, inspect available and missing variants, or open a verified analysis. The [main Explorer](outputs/explorer/index.html) links to the same page. The [original A10 dashboard link](outputs/explorer/runs/c90658ee66153862120315c5.html#signal-effectiveness) is preserved.

## Coverage of the saved research

The inventory has 524 source records. Seventeen records open complete analyses backed by 15 full-detail host records. Two partial-detail records refer to independently audited reproductions of the same active result. Counts refer to source provenance and include equivalent strategies recorded by separate experiments.

| Availability | Inventory records |
|---|---:|
| Complete | 17 |
| Verified full reference, missing one or more variants | 40 |
| Partial weekly evidence, incomplete set | 41 |
| Summary evidence, incomplete set | 342 |
| Signal sales disabled | 64 |
| Dynamic allocation | 20 |

In total, 423 records with enabled signal components lack complete attribution. Thirteen published host analyses have one component and two have two components. The historical inventory contains no complete three-component set. An eight-coalition constructed fixture covers that case. The [availability inventory](outputs/explorer/attribution_availability.json) gives the record-level results and diagnostics.

## Verified reference portfolios

Each row below covers 448 aligned weeks, from 5 January 2018 through 31 July 2026. CAGR and drawdown use the reported net basis. The last column compares after-tax wealth following final settlement. Protection is passive maximum drawdown minus active maximum drawdown.

| Portfolio | Component sale fraction | Passive → active CAGR | Passive → active drawdown | CAGR difference | Protection | Terminal wealth difference |
|---|---|---:|---:|---:|---:|---:|
| G | Stocks 50% | 12.01616% → 11.16052% | 22.53250% → 16.39435% | −0.85565 pp | +6.13815 pp | PLN −168,803.77 |
| H | Stocks 25% | 12.01323% → 11.92536% | 23.66833% → 20.33502% | −0.08787 pp | +3.33330 pp | PLN −17,787.61 |
| E20 | BTC 100% | 16.64858% → 16.81089% | 33.67129% → 26.93243% | +0.16231 pp | +6.73886 pp | PLN +45,059.92 |
| A10 | Stocks 50%, BTC 100% | 13.65117% → 14.07445% | 32.98801% → 20.86561% | +0.42328 pp | +12.12240 pp | PLN +97,309.53 |

G and H have zero BTC funding. Their weekly closing NAV differences against passive were PLN −325,023.68 and PLN −112,166.19. E20’s weekly NAV advantage was PLN 9,207.79. Its historical-scenario record and the fixed-benchmark E20 record independently matched the same passive record and produced the same differences. The individual exports identify every source directory, stable record ID, recorded engine revision and file hash. [G](outputs/explorer/attribution/8ffd86a431a01ebc9539b823/attribution_summary.json) · [H](outputs/explorer/attribution/01d3862208f91828f4926b31/attribution_summary.json) · [E historical](outputs/explorer/attribution/33e3b3dc96ca84926e4fc532/attribution_summary.json) · [E20 fixed](outputs/explorer/attribution/8ca26dfb3ad9afc19abffd21/attribution_summary.json) · [A10](outputs/explorer/attribution/a10/attribution_summary.json)

| Portfolio | Verified full variants | Missing variants |
|---|---|---|
| A05 | SB | P, S, B |
| C15 | P, SB | S, B |
| C20 | SB | P, S, B |

These counts come from discovery. P disables all signal-driven sales. S, G and B identify stocks, gold and BTC. Combined letters retain the selected strategy’s positive sale fractions for those assets.

## Compatibility and provenance

1. Read the funded weights and effective action and sale fraction of each funded asset from the source result row. Validate those fields and the remaining signal parameters against the recorded effective configuration using the engine’s configuration resolver. An absent field for an unfunded asset is inapplicable. Unknown actions and missing fractions on funded assets block exact attribution. This release supports the verified disabling semantics of `sell_fraction_current`.
2. Verify each clean recorded Git revision with `git ls-tree <revision> -- work/src work/backtest.py`. The reviewed source tree is `edf9aa50eb57432cf3d19ea1836b40d54693a7af` and the entry-point blob is `c83fb5252235f553b46923a1733b6e976275086e`. Both objects and specification version 3.1 must match. G and H satisfy this check at revision `efe190e9a9b0fc5337ba7fa597b07bd9980f7c66`. The explicit A10 definition additionally pins its source IDs, paths and allowed revisions.
3. Index the source hashes, effective settings, resolved configuration, initial balances, weekly dates, normalized inputs, dated market returns and signal audit. Retain the data settings, tax settings, signal timing, initial state, costs, weights and rebalancing policy. Remove only the per-asset intervention and output/config-file location metadata from the full-run comparison. Check fixed targets throughout each run, weekly NAV continuity, transaction counts, commissions, slippage and terminal reconciliation. A complete set undergoes field-by-field comparison against its passive reference after indexed discovery.
4. Prefer full audited evidence and retain all compatible duplicate IDs. The selected full active record anchors its own analysis. Within a mask, prefer the host itself, then its experiment, then source path, CSV row and stable ID. Explicit definitions pin the primary records. Invalid definitions produce diagnostics and suppress affected analyses while unrelated records remain available.
5. For summary and partial results, compare reported scalar outcomes where the resolved policy, calendar and input evidence agree. The interface lists scalar candidates separately. A full active replay of a partial result must agree on source provenance, effective configuration, reported outcomes and the archived weekly portfolio file. A grid replay must reproduce the archived prepared-input fingerprint. Before an active replay is available, audited subsets can be identified by the same policy and source evidence plus the partial run’s dated market returns or the grid’s prepared-input fingerprint. Disagreement between the candidate audits blocks their acceptance.

## Attribution and exports

For each component *i* and coalition *T* excluding it, weight the marginal change *V(T ∪ {i}) − V(T)* by *|T|! (n − |T| − 1)! / n!*. Contributions sum to the fully enabled outcome minus the passive outcome. The calculation checks this identity for every scalar metric and weekly NAV observation. Reported net CAGR and drawdown protection use percentage points. Drawdown utility is the negative of maximum drawdown. Sharpe and Calmar use native units. Final weekly NAV and after-tax terminal wealth are separate PLN measures.

For a subset *U*, the interaction is the alternating sum of *V(T)* over all subsets *T* of *U*, with sign *(-1)^(|U|−|T|)*. For three players this yields three pair effects evaluated with the third player disabled and one three-way effect. Shapley allocates each such effect equally across its participating components. The decomposition describes the saved simulations under their joint tax, trading and allocation rules.

Existing A10 export paths, CSV columns, JSON metric fields, results and set definition remain compatible. The weekly and annual A10 attribution CSVs are byte-identical to their pre-change exports. The summary adds `coalitions`, `unfunded_assets` and general formulas. Every old summary field other than the expanded formula dictionary compared equal. For other sets the weekly and annual data use their actual masks. The two-player interaction keeps its original `interaction` key. Three-player outputs include `interaction_SG`, `interaction_SB`, `interaction_GB` and `interaction_SGB`. The new availability JSON uses schema version 1. Its HTML counterpart embeds the data for local browsing.

## Prepare missing configurations and rebuild

From the repository root, copy the generator command displayed on a strategy’s availability page. For A05:

```sh
python research/17_a10_behavior/generate_coalitions.py --record 122b007a79d7171391de982e
```

The CLI prepares and verifies the market inputs without simulating the portfolio. It writes the YAMLs and request manifest under `research/17b1_2_coalitions/configs/<record-id>/request-<masks>/`. The manifest records source hashes and row, required and available variants, config hashes and exact manual run commands. Apart from the sale-fraction intervention, it changes the reporting run name and output directory. Serializer metadata is removed from runnable YAML. Each config directs the engine to the separate `research/17b1_2_coalitions/runs/` directory. Publication uses a staged directory. Repeated identical requests reuse the files, and conflicting requests or existing named run directories are rejected.

For grid points, the generator verifies the base strategy hash, reconstructs the documented scan overrides or in-sample weight grid, verifies the result-row parameters and checks the ordinary run’s prepared input against the archived grid fingerprint. It reports when a different optimizer asset union or calendar prevents a faithful run. When the original result has only lower-tier evidence, the full active reference can itself be a missing simulation.

To rebuild and open the report locally:

```sh
python research/17_a10_behavior/build_explorer.py
chromium research/17_a10_behavior/outputs/explorer/effectiveness.html
```

The central entry point is `research/17_a10_behavior/outputs/explorer/index.html`. Copy the whole bundle when moving it. Building reads saved runs. The browser only navigates local files and copies instructions. No additional historical simulations were run during implementation.

## Changed files

| Area | Files in this directory |
|---|---|
| Coalition math, audit and indexing | `attribution.py`, `coalition_evidence.py`, `coalition_catalog.py` |
| Build, config generation and error isolation | `build_explorer.py`, `generate_coalitions.py`, `research_inventory.py` |
| Strategy and availability pages | `effectiveness.html`, `effectiveness.js`, `overview.html`, `overview.js`, `plot_behavior.py` |
| Dynamic series, tables and date selection | `attribution_view.py`, `attribution.js` |
| Regressions | `tests/test_coalitions.py`, `tests/test_attribution_browser.py` |
| Documentation | `README.md`, `IMPLEMENTATION_REPORT_17B1_2.md` |

The regenerated standalone dashboard and its analytical CSV/JSON exports compare byte-for-byte equal to the tracked files. The Explorer is generated locally in the Git-ignored output directory. Engine code, research inputs, historical results, stable IDs and browser storage keys were preserved.

## Validation and operational limits

The final build took **44.44 seconds**. The relocatable bundle contains 173 strategy dashboards and totals **59,184,088 bytes (56.44 MiB)**, including one shared Plotly library. The availability page is 467,910 bytes, its structured JSON is 465,640 bytes, and the 15 sets of analytical exports occupy 1,597,495 bytes combined. The build reported zero source-directory or explicit-definition errors. In this inventory 410 records offered a generation command and 99 had scalar evidence for more than one mask.

The complete Explorer and dashboard regression suite passed **93 tests in 81.04 seconds**, including 14 browser cases. Reproduce with:

```sh
DASHBOARD_CHROMIUM=/usr/bin/chromium python -m pytest -q research/17_a10_behavior/tests
```

The tests cover all seven nonempty asset subsets, permutations of the components, signed marginal contributions, inclusion–exclusion interactions, eight aligned fixture paths and dynamic chart/table generation. They also cover missing and unsupported settings, unknown engine revisions, conflicting normalized inputs, deterministic duplicates, invalid explicit definitions, audited subsets of partial runs and the original A10 reference values. Configuration tests verify full and grid provenance, preserved unrelated settings, input preparation, idempotent writes and protection of completed runs. Rediscovery was tested by supplying an existing archived simulation under new provenance. A separate CLI smoke test using an isolated copy of A05 wrote exactly P, S and B YAMLs plus a manifest, and created no results directory.

Playwright opened local files in system Chromium with networking disabled at desktop (1366 px) and narrow (390 px) widths. It exercised the availability filters, complete and incomplete strategy navigation, generated command text, summary-only scalar comparisons, and the one-component G and two-component A10 charts. The suite also exercised historical shortcuts, zoom, hover, auto-scaling, export download, group/preferences persistence after regeneration and the existing dashboard controls. The offline attribution checks recorded zero JavaScript errors and zero external requests. A10 screenshots showed the cards wrapping to a single column on the narrow viewport.

### Limitations and deviations

The historical demonstration covers one- and two-component sets. Three-component math, reconciliation, interactions and figure construction were verified with constructed data. Dashboard generation and browser tests used the existing offline architecture. No graphical redesign, individual signal-cycle counterfactual or rebalancing analysis was introduced.

The comparison currently requires locally verifiable revisions and the recorded market source files at their documented paths. Different archived representations can prevent an exact match even when strategy names and headline returns agree. Four optimization winner summaries lack a standalone resolved run configuration in the ordinary summary row. Their grid-point records remain separately inspectable. For grid points, generation is conditional on the final prepared-input check. Walk-forward records stay visible with the allocation-schedule limitation. An individual signal intervention could change the optimizer’s next portfolio. There was no complete historical eight-run example, and browser behavior was verified in Chromium only.
