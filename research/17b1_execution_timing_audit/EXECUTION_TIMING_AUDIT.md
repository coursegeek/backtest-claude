# Execution timing and price audit

**Verified. A10 changes exposure at the opening boundary of a weekly calculation.** The Friday on a trade is the key of the week **receiving** the new exposure. A buyer earns the entire next weekly asset return on the purchase. A seller gives up that entire return on the portion sold. There is no intervening mark from the prior valuation to the first tradable session. This explains both reported transactions. Changing a tooltip would resolve the date ambiguity but would leave this economic assumption intact.

Reviewed V2 commit `af9335daa2b2f598dd25f4c7a1a755b6fef7279c`, branch `claude/youthful-darwin-sbyvlk`. All repository source line numbers below refer to that revision. The fixed A10 manifest records clean revision `8ab44272f9ee9b1edc72b48d2d5a42cd26c65a95`. At both revisions Git identifies `work/src` by tree `edf9aa50eb57432cf3d19ea1836b40d54693a7af` and `work/backtest.py` by blob `c83fb5252235f553b46923a1733b6e976275086e`.

**Evidence language.** *Verified* denotes saved records, executable code or a reproducible check. *Supported inference* denotes an economic interpretation of those observations. *Unverified* denotes a proposition the evidence does not establish. *Requires additional data* and *Requires a future design decision* identify different prerequisites. Monetary amounts below are in PLN unless described as prices or fixture units. Reconciliation uses source precision before rounding.

## One week has several dates

| Asset or ledger | Source observation period and source label | Modeled availability and evaluation | Start and end marks for the booked return |
|---|---|---|---|
| Stocks, signal | Schwert last trading observation through 1927. From 1928, rebased SPX weekly bar close. Its source timestamp identifies the first trading day of the bar. | Canonical loader assigns Friday key K as availability, including historical Saturday exceptions below. Tested at end-of-week step 6 with Sunday cutoff. | Signal level drives the SMA only. |
| Stocks, investment | French weekly market total return. Dated by provider, joined to Friday of the same Mon–Sun week, including a Thursday or Saturday source date. | Source date used as return availability. Loaded in advance, applied in step 4. | Previous cumulative book mark to this week's synthetic price component, plus dividend treatment. Exact tradable levels or opening marks absent. |
| Gold | Actual A10 source is the Monday-labeled weekly TVC/OANDA proxy with some FOREXCOM fills. | Assumed available at K. A genuine daily fixing adapter would retain the date of the last fixing of that week. | Ratio of this and previous retained proxy prices. Specific fixing or deal time unavailable. |
| BTC | Monday source-week start through Sunday close. Friday K is inside the candle. | Actual CSV close date K+2 days. Step 6 admits the observation through Sunday. No exchange timestamp or publication lag. | Previous Sunday composite close to current Sunday composite close. Sale/purchase boundary is economically equivalent to the prior index mark, up to costs. |
| RF | French weekly RF dated with the factor record. | Same date mapping as market return. | One weekly multiplier on each post-trade RF balance. No daily cash rate or value date. |
| Portfolio | A single K joins these different intervals. | Confirmations carry K and the asset's separate availability date. | Start = previous retained ledger end. End = all sleeves after returns and immediate taxes. For a BTC-funded portfolio a Friday-labeled NAV can require Sunday information. |

Sources: [calendar.py L13–37, 117–139](../../work/src/calendar.py#L13), [availability.py L21–39](../../work/src/availability.py#L21), [data_loader.py L249–286, 408–422, 432–505, 508–571](../../work/src/data_loader.py#L249), [app.py L530–557](../../work/src/app.py#L530). All timing fields here are dates. Europe/Warsaw sets the default *as-of date*. It does not timestamp exchange closes.

| Recorded concept | Meaning in the executing code |
|---|---|
| `week_key` | Friday of the Monday–Sunday week. A reporting coordinate for market, signal, trade and NAV rows. |
| `available_at` | Earliest modeled **date** the point can be used. Actual provider release time is generally unknown. |
| `evaluation_time(K)` | Sunday K+2. The loop admits this week's signal point if available by then. It does not separately run the stock signal on Friday evening. |
| Confirmation | Strict band comparison and direction-specific consecutive observation count change the confirmed state in step 6. The saved confirmation week is K. In A10 stocks can have Friday information and BTC Sunday information. The code records no wall-clock confirmation timestamp. |
| `decision_time(K)` | Sunday of the preceding calendar week, K−5 days. This helper expresses the boundary. The trade loop enforces sequencing through previously scheduled states and completed prior ledgers, rather than calling this helper on every trade. |
| `scheduled_execution_week` / `nominal_execution_week` | Signal row's planned Friday key / trade row's copy of that original target. |
| Booked or actual `execution_week` | Engine executes a due instruction in step 1 of the first retained week at or after its target. The trade stores that week's K. Explorer assigns `execution_week = week_key`. “Actual” refers only to the engine posting. |
| `pipeline_step` | Order within the accounting calculation. 1 = signal trade, 3 = rebalance, funding or payment, 5 = immediate tax/dividend entries. These are not clocks. Terminal liquidation is a separate phase at the last key. |

The specification explicitly calls for T+delay, post-transaction weights for the current return, separate terminal settlement and Sunday BTC availability. The subsequent clean-room adjudications cover source mapping, pre-start queues, inception, units/dividends, parameter precedence and overlapping executions. [Specification v3.1 L5, 52–53, 80–88, 123–136, 378](../../input/python_backtest_specification_v3_1.csv#L80) · [Adjudications Q-005, Q-012/014/016/019/022/027/043](../../work/implementation_questions.csv#L6) · [Implementation notes L971–1012](../../work/IMPLEMENTATION_NOTES.md#L971)

## What receives the return

The CLI dispatches to preparation and the same central engine used for scans and optimizer candidates. A run builds its retained weeks, effective parameters and per-week market records, composes its funding and tax hooks, runs the portfolio, then settles a copy of the final snapshot. Preloading this table is distinct from reading a return into a trading decision. [Entry point L15–34](../../work/backtest.py#L15) · [CLI L229](../../work/src/cli.py#L229) · [app.py L401–562, 613–633, 788–815, 980 onward](../../work/src/app.py#L788)

| Order | Verified transition and timing consequence |
|---|---|
| Initialization | Inception is keyed one week before the first requested return week. Construct initial holdings from funded weights and reconstructed **effective** states, open initial lots at synthetic unit price 1. No opening execution print. Continuations restore actual ledger, lots and unit marks. |
| 1. Pending executions | For each asset in canonical order, consume due states. A10 OFF sells the specified fraction of current market holding. Net proceeds increase that asset's dedicated RF reserve. ON spends the available reserve including fees to buy. A partial exit leaves the unsold position invested. Alternative `target_fraction_of_sleeve` sells only the excess over its specified within-sleeve target. |
| 2–3. Dues and funding | Determine amounts due. A calendar trigger or prior end-of-week band breach resizes strategic sleeves. An OFF sleeve generally preserves its current asset/RF split. Sales and reserve releases provide cash, payments precede buys and reserve top-ups. Without a rebalance, a positive due can cause sell-to-pay. Several assets and both trade steps can affect a single return week. |
| 4. Returns | All final step-3 market balances receive their respective full weekly gross returns. All RF components receive the full weekly RF return. No part of the interval is assigned to the holdings disposed of in steps 1 or 3. A sale followed by a rebalance uses the holdings **after both**. |
| 5. Dividends and immediate tax | Asset values already contain total return. For stocks with supplied dividend return d, the lot unit mark grows by 1+R−d. Gross dividend = pre-return stock balance × d. Dividend tax is withheld and net dividend opens units at the new book mark. Tax on positive RF income is withheld per applicable profile. Adding the dividend a second time would overstate NAV. |
| 6. Signal and close | Observe only retained current-week data admitted by availability. Update confirmed state, schedule future execution, check end-of-week hooks including band deviation. Save post-tax closing ledger and return = NAV_end / NAV_start − 1 (positive start). Weekly settlement excludes final liquidation and terminal-only taxes. |

[engine.py L219–233, 263–323, 375–396, 419–434, 560–681](../../work/src/engine.py#L595) · [rebalancing.py L55–102, 202–283](../../work/src/rebalancing.py#L202) · [costs.py L34–46](../../work/src/costs.py#L34) · [cost_basis.py L77 onward](../../work/src/cost_basis.py#L77) · [tax.py L291 onward, 366–397](../../work/src/tax.py#L291) · [reporting.py L61–105, 236 onward](../../work/src/reporting.py#L236)

**Execution valuation.** On a purchase, gross = cash / (1 + commission rate + slippage rate), and units = gross / current book unit price. On sale the engine disposes of a fraction of outstanding units, realizes net proceeds less allocated basis, and reduces the holding at its ledger value. Slippage is a proportional charge. There is no price lookup on a Monday or execution-week Friday. For stocks, even “at the prior SPX close” would misidentify the asset. For BTC the index ratio gives prior-Sunday-close economics, but the PLN book unit is not one bitcoin.

## The two reported transactions

Both identities match the standalone Explorer's declared active [fixed A10 run](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/) and its [export fingerprint](../17_a10_behavior/outputs/analysis_summary.json#L2). A separate [active historical scenario run](../13_btc_return_scenarios/runs/20261130T183252_A_defensive_active_2018_2026_BTC100/) has byte-identical trade, signal and weekly portfolio files. The screenshots' originating browser page cannot be uniquely inferred from those identical numbers. The Explorer numbers trades in source order within each run and joins the confirmation on asset and confirmation key. Both rows also match direction, reason, gross amount, phase and nominal week. [behavior_data.py L170–187](../17_a10_behavior/behavior_data.py#L170) · [export rows 27 and 31](../17_a10_behavior/outputs/transaction_events.csv#L27)

In the tables, V = verified saved value, C = calculated from verified records, I = supported economic inference. Balances are for the named asset and its dedicated reserve. Composite NAV includes the other sleeves.

### Stocks purchase T0030

| Date or boundary | Observation, state and instruction | Holding / reserve and accounting |
|---|---|---|
| Apr 6–10, 2026 | V: SPX weekly bar source date Apr 6. Close 158,440.76028, SMA40 155,193.96700, OFF 152,090.08766, ON 158,297.84634. Close strictly above upper band, one observation required. Available Apr 10. | V: Apr 10 closing stocks 1,036,315.32, reserve 989,166.98. Effective OFF. Portfolio NAV 3,316,530.16. |
| Week of Apr 10, step 6 (evaluation cutoff Apr 12) | V: confirmed ON, effective OFF through this week. ON pending for key Apr 17. | No trade on the confirmation row. Other start balances for the next transition include gold 941,197.05 and BTC reserve 349,850.82. |
| Start boundary of week keyed Apr 17, step 1 | V: ON effective. One stocks buy, original reason `signal_reentry`. C: implied unit valuation 2.478725163 = gross / 398,465.09192 synthetic units. I: full next return starts on the new investment. | V: gross 987,685.45, commission 987.69, slippage 493.84, cash spent 989,166.98. Holding **2,024,000.77**, reserve **0.00**. NAV after signal and before returns 3,315,048.63. No other trade or amount due. |
| Return interval keyed Apr 17 | V: stocks +4.7900%, gold +1.724851%, RF +0.0700%. BTC +4.350867% applies to zero market holdings. The SPX signal change was +4.535053% (C). | V: NAV after returns 3,428,477.41. Stock gross dividend 461.42 (2026 estimate), dividend tax 87.67, RF interest tax 46.53. |
| End ledger keyed Apr 17 | V: stocks ON. Stock signal observation 165,626.13208. BTC information for this portfolio week extends to Apr 19. | V: stocks 2,120,862.74, gold 957,431.29, BTC reserve 350,049.18, residual RF base below a cent. **NAV 3,428,343.21**. |

Apr 13 is the proposed next Monday under an eligible-session rule. The saved Monday timestamp on the *next SPX bar* is not an opening quote. No investor fill or overnight return can be reconstructed from it. [Raw signal L5546](../../input/data/US_STOCK_PRICE_WEEKLY_1885_2026.csv#L5546) · [signals L1295 and 1298](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/signals.csv#L1295) · [trade L31](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/trades.csv#L31) · [weekly ledger L433–434](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/weekly_portfolio.csv#L433) · [tax journal L649–651](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/tax_events.csv#L649)

### BTC sale T0026

| Date or boundary | Observation, state and instruction | Holding / reserve and accounting |
|---|---|---|
| Nov 10–16, 2025 | V: candle starts Nov 10, key Fri Nov 14, close date Sun Nov 16. Price 94,290.27, SMA50 102,983.40140, OFF 98,864.065344, ON 107,102.737456. Strictly below lower band, one observation required. | V: BTC 362,151.49, reserve 0.00. Closing portfolio NAV for key Nov 14 is 3,177,228.59, including the BTC move through Sunday. |
| Sunday availability, step 6 | V: confirmed OFF, still effective ON, OFF due in week keyed Nov 21. | Shares were exposed to the preceding week's BTC loss. No sale using Friday Nov 14 information. |
| Start boundary of key Nov 21, step 1 | V: OFF effective, one `signal_exit`, full position sold. C: gross / 53,342.47868 book units = 6.789176303 per unit. I: no mark between confirmation close and sale. | V: gross 362,151.49, commission 362.15, slippage 181.08, net 361,608.26. BTC **0.00**, reserve **361,608.26**. Basis 107,903.93, realized gain 253,704.34. NAV after signal and before returns 3,176,685.37. No further trade or payment. |
| Nov 16–23 BTC interval (Nov 21 reporting key) | V/C: next index close 86,849.17. Return = 86,849.17 / 94,290.27 − 1 = −7.891694%. No BTC holding receives it. Stocks −1.9300%, gold −0.509444%, RF +0.0700%. | V: reserve earns 253.13 gross, RF tax 48.09. NAV after returns 3,139,923.84. Stock gross dividend 360.87, dividend tax 68.57. |
| End ledger keyed Nov 21 | V: BTC OFF, no pending new confirmation. | V: BTC 0.00, BTC reserve 361,813.30, stocks 1,565,220.63, gold 1,212,773.25. **NAV 3,139,807.18**. |

The −7.89% is an entire Sunday-to-Sunday return. It does not measure the change between confirmation and the first actionable BTC quote. [Raw candles L801–802](../../input/data/BTC_REAL_weekly_2010_2026.csv#L801) · [signals L1234 and 1237](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/signals.csv#L1234) · [trade L27](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/trades.csv#L27) · [weekly ledger L412–413](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/weekly_portfolio.csv#L412) · [tax journal L596–597](../15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10/tax_events.csv#L596)

For both examples the diagnostic reads the preceding closing ledger, applies the saved asset and cash deltas, independently marks stocks, gold, BTC and RF, then subtracts the two immediate taxes. It also rebuilds both SMAs and thresholds from normalized input observations and compounds the relevant return history from unit price 1 to reproduce each implied trade mark. It checks all four NAV milestones at source precision. `nav_after_returns` includes the dividend gross. The inventory and proposal explain why the tax proxy or an index level cannot supply a missing fill.

## Confirmation, delay and historical scans

**Verified.** `delay_weeks` is a positive integer offset in **calendar week keys**. With an uninterrupted calendar the interpretation proposed in the request is correct.

| Existing setting | Booked at the start of | Whole extra accounting intervals waited after the first opportunity |
|---:|---|---:|
| 1 | T+1 | 0 |
| 2 | T+2 | 1 |
| 3 | T+3 | 2 |
| 4 | T+4 | 3 |

This counts intervals after **confirmation**. Two qualifying weekly observations are a separate wait before the instruction exists. The SMA includes the current observation. Equality at a band does not qualify. Confirmation counters reset after a nonqualifying observation or a gap between observed weeks. The SMA can span a flagged gap. A late/missing week can postpone a posting beyond its nominal date. Under a prior-price carry policy an inserted point can enter the signal window; it is flagged and comes only from earlier history. A10 uses error policies. [signal_analysis.py L30–99](../../work/src/signal_analysis.py#L30) · [signals.py L11–39](../../work/src/signals.py#L11) · [confirmation.py L23–43](../../work/src/confirmation.py#L23) · [validation.py L145–160](../../work/src/validation.py#L145)

Global default 1. Configuration resolves CLI before file before defaults, then asset, global and default signal settings within each layer. Minimum 1 is validated per effective asset. A scan changes the scanned asset's value, uses a common prepared calendar/warm-up and reports the grid offset. Threshold scans keep the scalar delay. The walk-forward delay dimension, when enabled, applies its grid-point override to the relevant parameters. The ordinary weight optimizer ranks candidate results from its supplied history. [config.py L62, 106–110, 381–418](../../work/src/config.py#L390) · [scans.py L122–205, 241–287](../../work/src/scans.py#L147) · [walk_forward.py L134–191, 246–279](../../work/src/walk_forward.py#L147) · [optimizer.py L301–317, 368–389](../../work/src/optimizer.py#L301)

The queue appends each transition; an opposite confirmation does not cancel its predecessor during an ordinary run. Due items are popped in confirmation order, including multiple items overdue at the next retained key. Identical effective targets are no-ops; opposite due targets can cause two trades and costs before a single return. In pre-start reconstruction, all prior observations feed the tracker. Due targets before the start update state without financial transactions. Targets due at or after start stay pending. Boundary changes in walk-forward are a separate explicit adoption/cancellation policy for replaced trackers. Price-based asset returns spanning dropped weeks use the prior retained mark; the French leg takes the provider’s single record at the retained key (Q-012 documents a two-week provider return around the 1933 closure). A dropped calendar cannot be interpreted as a complete executable path. [scheduling.py L12–39](../../work/src/scheduling.py#L12) · [signal_analysis.py L149–165, 196–232](../../work/src/signal_analysis.py#L196) · [engine.py L535–557, 595–604, 633–644](../../work/src/engine.py#L595) · [walk_forward.py L487–547](../../work/src/walk_forward.py#L487) · [app.py L532–550](../../work/src/app.py#L532)

**Historical interpretation.** In the saved Research 05b gold study five four-point delay grids really compare 0/1/2/3 extra intervals. For SMA50, ±2%, confirmation 2, the reported after-tax CAGRs in key-offset order are 9.296%, 9.798%, 10.123% and 9.482%. The best point in that grid is offset 3, or **two** extra intervals. Two other grids favor offset 1. This is a within-model result. The 54 threshold rows in Research 07 stocks and the 45 + 48 rebalance rows in Research 02/03 BTC retain delay 1. They provide no independent test of deliberate extra waiting. The 16 combined BTC/gold grid rows in Research 06 include gold offsets 1, 2 and 3. The audit found the stored offsets consistent with the code. A claim that investors gained by waiting exactly that many full weeks after receiving a signal, or by trading on those Fridays, is unsupported. No independently sourced statement of every earlier author's intent was available. [Gold example, grid rows 2–5](../05b_gold_delay/20261130T175107_gold_ma50_thr2_conf2/grid_results.csv#L2) · [stock grid](../07_stocks_signals/20261130T175653_stocks_ma30_conf1/grid_results.csv#L2) · [BTC grid](../02_btc_signals/20261130T170534_btc_ma20_thr0/grid_results.csv#L2)

## Executed diagnostics and price feasibility

[diagnose.py](diagnose.py) calls the existing engine on tiny artificial portfolios. A–F start at 100. Commission, tax and slippage are zero to isolate exposure. The alternative column is stand-alone arithmetic using a stipulated next price. RF is flat except in C, where its 1% accrues after the trade. A common mark for both assets in G is a fixture assumption. Neither the stipulated marks nor the holiday are historical A10 evidence.

| Scenario | Exposure before / after the opportunity | Weekly engine end NAV | Arithmetic at first eligible price | Weekly minus alternative |
|---|---|---:|---:|---:|
| A. Buy, Friday 100 → Monday 110 → Friday 115 | Weekly buys 1 unit before gap. At open, 100 buys 100/110 units. | 115.0000 | 104.5455 | +10.4545 |
| B. Sell, 100 → 90 → 85 | Weekly exits 1 unit for 100. Investor holds it through −10 gap, then receives 90. Neither holds through 90 → 85. | 100.0000 | 90.0000 | +10.0000 |
| C. Sell 30%, 100 → 110 → 115 | Both retain 0.7 unit after sale. RF = 30 or 33 before 1% accrual. | 80.5 + 30.3 = 110.80 | 80.5 + 33.33 = 113.83 | −3.03 |
| D. BTC exit, Sunday 100 → first later quote 103 → next Sunday 95 | One unit remains at risk until that quote. The weekly exit misses the intervening gain. | 100.00 | 103.00 | −3.00 |
| E. Exit, offsets 1/2/3/4 | Until the exit week both hold the asset through 0/1/2/3 full +2% intervals. Alternative also holds through that week's +1% gap. No subsequent RF growth. | 100 / 102 / 104.04 / 106.1208 | 101 / 103.02 / 105.0804 / 107.182008 | −1 / −1.02 / −1.0404 / −1.061208 |
| F. Monday closed, next open Tuesday 105, week ends 108 | Engine has no holiday/open input and buys 1 unit at boundary 100. First eligible session buys 100/105. | 108.0000 | 102.8571 | +5.1429 |
| G. Partial exit and band rebalance | Prior stocks 75, gold 50 after drift. Gross weekly stock signal sale 22.50; stock band sale 8.75, gold purchase 12.50, reserve release 3.75. Start-return balances 43.75 stocks / 18.75 reserve / 62.50 gold. | 131.5625 | 134.6080 | −3.0455 |

G marks stocks up another 10% before execution (gold flat), so the alternative executes at a total NAV of 132.50. It sells 30% of 82.50, then restores 50/50 sleeves with the stock sleeve 70% invested. Stock exposure is 46.375, reserve 19.875 and gold 66.25. Only 46.375 earns 115/110 − 1. Weekly accounting applies the full 15% to 43.75 instead. The discrepancy comes from both **when** and **how much** was traded. The script also checks an overdue instruction and a buy whose gross amount and journal row are unchanged when its execution-week return is replaced by +80% or −80%.

**Information look-ahead.** No use of the next return in the A10 buy/sell decision or gross amount was found. Week K signals cannot change K's already-applied exposure. Walk-forward physically slices market data and filters signal availability before the out-of-sample cutoff, fits on the training view, and passes the selected state into the corresponding test segment. With weekly observations, the latest prior BTC Sunday is before the next week's first session. Processing multiple training windows in a batch does not give a window the later selections. The synthetic future-perturbation regression verifies that changing later data leaves earlier selection, trades and NAV unchanged. In-sample optimization and retrospective choice among completed experiments still use hindsight by design. [app.py L257–302](../../work/src/app.py#L257) · [walk_forward.py L352–399, 561–587, 657–683](../../work/src/walk_forward.py#L666) · [walk-forward perturbation test L50–82](../../work/tests/spec/test_walk_forward_spec.py#L50)

**Verified availability exception.** Of 418 early Schwert rows, 397 identify a Saturday source observation but the stock loader records Friday availability. The first is keyed Jan 2, 1920 and uses Jan 3. A Friday as-of completion check admits this point one day early. This is a concrete information leak for a historical **Friday-as-of signal read**. It does not demonstrate a premature portfolio order: normal week-end evaluation is Sunday and earliest execution is next week. It does not occur in the A10 dates. A related general limitation is that dates cannot distinguish Friday morning from Friday after publication. The dividend construction and French data vintage also preclude a blanket point-in-time guarantee. [Raw rows L2–4](../../input/data/US_STOCK_PRICE_WEEKLY_1885_2026.csv#L2) · [stock adapter L279–286](../../work/src/data_loader.py#L279) · [completion check L72–82](../../work/src/validation.py#L72) · [inventory](EXECUTION_DATA_INVENTORY.md)

**Supported inference on fills.** A completed closing observation cannot justify an unconditional fill at that same historical mark. A stock close-based purchase has no established entitlement to the return before the next eligible session. A BTC index has no executable order book. A post-candle market order could be close to the index mark, but no matching price, side, spread, venue, latency or capacity was demonstrated. A predetermined order submitted before confirmation would be a different strategy. Generic slippage deductions do not measure overnight gaps. For a buy a positive gap favors the weekly convention; for a sale it disadvantages it. Both signs occur in the fixtures. **Requires additional data:** the distribution and sign of these gaps conditional on the real strategies' trades, and the portfolio effect after costs, taxes and subsequent rebalancing.

## Which existing results depend on this assumption?

Verified counts below come from the corresponding saved `trades.csv` files, filtering `phase=weekly`. They count trade rows, so a two-leg rebalance can contribute two. These indicate opportunities for sensitivity, not a measured bias or a ranking.

| Saved strategy | Stock signal trades | BTC signal trades | Band legs | Sell-to-pay legs |
|---|---:|---:|---:|---:|
| A10, all signals | 12 | 7 | 5 | 6 |
| A10 stocks only | 12 | 0 | 3 | 15 |
| A10 BTC only | 0 | 7 | 3 | 3 |
| A10 passive | 0 | 0 | 3 | 6 |
| A05 | 12 | 7 | 5 | 12 |
| C15 | 12 | 7 | 8 | 9 |
| C20 | 12 | 7 | 14 | 12 |
| E20 fixed | 0 | 7 | 13 | 6 |
| G no BTC / H no BTC | 12 / 12 | 0 / 0 | 0 / 2 | 10 / 10 |

Sources: [A/B coalition paths and IDs](../17b1_signal_attribution/attribution_set.json) · [fixed candidate runs](../15c_fixed_benchmarks/runs/) · [G/H control runs](../14_btc_stagnation_bear/runs/) · [17B.1.2 verified families L20–40](../17_a10_behavior/IMPLEMENTATION_REPORT_17B1_2.md#L20).

- A10's reported **+0.42328 pp** after-tax CAGR, **+12.12240 pp** drawdown protection and **+97,309.53 PLN** terminal advantage are comparisons within a common weekly model. Differing technical trades show why changing execution in the active leg alone, or charging a single ex-post haircut, cannot recover executable attribution.
- Zero sale fractions eliminate that component's signal trading. A passive portfolio can still transact for rebalancing, payments and liquidation. A genuinely untouched buy-and-hold interval with identical start/end marks and cash flows is insensitive to an intraperiod trade convention; a changed proxy or entry/settlement rule can still alter its endpoints. Signal observations and confirmation counts remain useful if the signal feed and its availability stay the same.
- Stocks, BTC and gold single-asset parameter comparisons can change with fills. Gold has additional instrument risk. Synthetic BTC scenarios describe hypothetical weekly paths with no uniquely defined intraperiod prices. A05, C15/C20 and E20 also have material scope for rebalance interaction. The magnitude for any family remains unverified.
- In-sample rankings, thresholds, bands and delays may reorder. Walk-forward selected allocations, pending states, realized taxes and subsequent paths can diverge. Freeze the old choices for a timing-only sensitivity first. Reoptimize each training window for any later claim about the optimized new methodology. Fixed historical runs remain useful reference evidence.

Reproduction commands and test scope are in the [executive report](IMPLEMENTATION_REPORT_17B1_4.md). The [model proposal](EXECUTION_MODEL_PROPOSAL.md) covers Explorer labels, compatibility and the implications for Research 17B.2.
