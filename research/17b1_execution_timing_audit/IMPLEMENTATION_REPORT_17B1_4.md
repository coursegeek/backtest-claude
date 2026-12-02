# Research 17B.1.4 · Execution timing and price audit

**The Friday trade date in A10 identifies the accounting week. The position has already changed before that week's return is applied.** Neither reported transaction establishes the price a real investor could have obtained after confirmation. The stock example uses a synthetic portfolio unit derived from French market returns; the BTC example is economically valued at the preceding Sunday index close with modeled costs.

Review revision `af9335daa2b2f598dd25f4c7a1a755b6fef7279c` on `claude/youthful-darwin-sbyvlk`. The [timing audit](EXECUTION_TIMING_AUDIT.md) contains trade-by-trade reconciliation, source line references and controlled experiments. The [data inventory](EXECUTION_DATA_INVENTORY.md) identifies which prices exist. The [methodology proposal](EXECUTION_MODEL_PROPOSAL.md) specifies how to test executable alternatives.

## Answers and decisions

| Question | Finding | Classification |
|---|---|---|
| 1. Does the engine wait until Friday? | No Friday order or fill is modeled. The scheduled Friday identifies the week in which the pending instruction posts. Nominal and actual keys can diverge if a week is dropped. | Verified |
| 2. When is exposure changed? | Step 1 at the start of the accounting interval. The engine then determines dues, rebalances/funds, and applies the whole weekly return to the resulting positions. | Verified |
| 3. What valuation is used? | The previous ledger and its synthetic unit marks. Both reported gross amounts divided by their traded units reproduce those marks independently from saved weekly returns. | Verified |
| 4. Are Monday opening prices used? | No. The two A10 feeds for stock signal and stock investment are different, and neither supplies a session open. | Verified |
| 5. Are actual subsequent BTC prices used? | No post-confirmation quote enters the fill. The Sunday observation establishes the signal. Full next Sunday-to-Sunday exposure is already changed. Exact venue, time and spread are unknown. | Verified / requires additional data |
| 6. Was information look-ahead found? | No future weekly return or optimizer outcome was found driving earlier reviewed A10 decisions or walk-forward training decisions. **A separate historical exception is reproducible:** 397 Schwert stock observations are labeled available on Friday despite Saturday source observations. A Friday-as-of signal read can see them early. The Sunday-evaluated, next-week A10 orders do not exhibit that leak. Historical publication vintages of factors and smoothed dividends remain unverified. | Verified within stated scope / unverified vintages |
| 7. Are execution prices realistic? | A real investor cannot assume access to the prior valuation after seeing the completed signal. The weekly model omits the pre-fill gap and venue basis. Controlled cases show effects in either direction. A fixed slippage charge does not establish fill feasibility. | Supported inference |
| 8. What did earlier delay experiments measure? | On a continuous calendar, offsets 1, 2, 3 and 4 mean 0, 1, 2 and 3 extra whole accounting intervals. The saved gold rankings are valid on that scale. Reviewed stock and BTC grids retained offset 1. Claims of a deliberate one-week wait at offset 1 or of execution at Friday prices would misread them. | Verified semantics; earlier verbal intent unverified |
| 9. What better data exist locally? | Weekly signal closes, weekly total/RF returns, smoothed dividend estimates and weekly proxy/index histories. They reconcile the legacy results. No verified time-matched stock open, tradable gold quote or subsequent BTC execution observation was found in the V2 sources. | Verified inventory / requires additional data |
| 10. Which research might change? | A05/A10/C15/C20, the two A10 single-component runs, E20, G/H and the asset scans have signal-price exposure. Passive siblings can have rebalance and payment exposure. Timing-sensitive rankings and walk-forward choices may require complete retraining. Materiality and direction for any historical strategy are unmeasured. | Supported inference / requires additional data |
| 11. Which architecture? | A versioned hybrid with weekly signals and reporting, plus timestamped marks, fills and return splits at intervening events. Preserve the existing weekly engine for historical reproduction. | Requires a future design decision |
| 12. What next? | Establish execution instruments and clocks. Reconcile a small stock/BTC data pilot, including no-trade controls and gaps of both signs. Then test matched passive and active variants under one methodology. | Recommended next phase |
| 13. Should 17B.2 proceed? | Split it. Universal descriptive analysis of recorded weekly episodes can proceed with explicit model labels. Defer investor-executable per-signal counterfactuals, including price advantage and marginal tax claims, until the evidence and accounting can support them. | Recommended research boundary |
| 14. What remains unresolved? | Instrument choice, calendar/publication accuracy, actual post-signal fills, RF accrual and settlement, ETF/index or gold proxy basis, dividend timing, and transaction-size/spread effects. Weekly endpoints alone cannot resolve them. | Requires additional data and future design decisions |

## Evidence from the two trades

| A10 trade | Verified signal and posting | Reconciled result |
|---|---|---|
| T0030, stocks reentry | Apr 10, 2026 close above upper band. Apr 17 booking key, previous unit mark **2.478725163**. Gross purchase **987,685.45 PLN** using **989,166.98 PLN** of reserve including costs. | Resulting **2,024,000.77 PLN** stock holding receives the entire +4.79% market return. Portfolio closes at **3,428,343.21 PLN** after immediate taxes. Actual Apr 13 opening valuation unknown. |
| T0026, BTC exit | Nov 14, 2025 key, Nov 16 availability. Nov 21 booking key, prior book unit **6.789176303**. Sale **362,151.49 PLN**, net reserve **361,608.26 PLN**. | No BTC market balance receives the next −7.891694% index return. Portfolio closes at **3,139,807.18 PLN**. The first actionable BTC quote after the Sunday close is unknown. |

Provenance is pinned by the [standalone export manifest L2–20](../17_a10_behavior/outputs/analysis_summary.json#L2). The active A10 benchmark and an equivalent historical scenario have identical weekly, signal and trade files. T0030 and T0026 are local Explorer ordinals. See [saved trade rows 27 and 31](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/trades.csv#L27), [engine posting and return order L595–646](../../work/src/engine.py#L595), [Sunday cutoff and delay L21–32](../../work/src/availability.py#L21) and [stock source-date handling L279–286](../../work/src/data_loader.py#L279).

## Verification and reproduction

From the repository root, run the two read-only diagnostics in the project's Python environment:

```bash
python3 research/17b1_execution_timing_audit/diagnose.py
python3 research/17b1_execution_timing_audit/inventory_check.py
```

[Engine diagnostic](diagnose.py) exercises A–G, including all four offsets, an overlapping signal and band rebalance, a dropped nominal week, and invariance of the trade when its subsequent return changes. It independently checks both saved NAV bridges, both reconstructed trade unit prices and signal thresholds, eight A10 artifact hashes and three matching files from the duplicate run. The alternative values are analytical calculations. For example, a 100-unit cash purchase before a move 100 → 110 → 115 ends at 115 under weekly accounting and 104.545455 at the stipulated next open. A 30% exit across a rising gap reverses the sign: 110.80 versus 113.83 including RF. The [inventory diagnostic](inventory_check.py) enumerates input coverage and compares 448 actual A10 weekly stock price-return intervals.

The targeted existing engine suite passed **155 tests**. It includes availability, scheduling, future-data perturbations, accounting invariants and out-of-sample training isolation using synthetic data. Reproduce with:

```bash
python3 -m pytest -o addopts="" -q -p no:cacheprovider \
  work/tests/unit/test_availability.py work/tests/unit/test_signals.py \
  work/tests/unit/test_scheduling.py work/tests/unit/test_engine.py \
  work/tests/spec/test_no_lookahead_spec.py work/tests/property/test_no_lookahead.py \
  work/tests/property/test_engine_properties.py \
  work/tests/spec/test_walk_forward_spec.py::test_no_future_data_in_training \
  work/tests/spec/test_risk_off_spec.py work/tests/spec/test_returns_spec.py \
  work/tests/spec/test_signals_spec.py work/tests/unit/test_walk_forward.py
```

The audit added four reports and two diagnostics under this directory. Engine source, Explorer, inputs and saved financial outputs were left intact. The saved A10 reference remains 448 weeks, **3,382,761.39 PLN** final weekly NAV and **3,097,589.94 PLN** after-tax terminal wealth. No experimental grid or historical strategy was rerun. Browser behavior was assessed from the source defining marker coordinates, hover text, transaction rows and strategy rules; no new browser interaction or screenshot was needed for the accounting audit.
