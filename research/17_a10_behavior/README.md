# Research 17 · Portfolio behavior

Open [the A10 dashboard](outputs/dashboard.html) in a browser with JavaScript enabled. The HTML embeds Plotly, its charts and the explorer data. It can be copied to another machine and opened offline.

## Run

From the repository root, using Python 3.10+ in a virtual environment:

```sh
python -m pip install -r research/17_a10_behavior/requirements.txt
python research/17_a10_behavior/plot_behavior.py \
  --run-dir research/15c_fixed_benchmarks/runs/20261201T105634_FIXED_A_defensive_BTC10 \
  --benchmark-dir research/13_btc_return_scenarios/runs/20261130T183252_A_defensive_passive_2018_2026_BTC100 \
  --output-dir research/17_a10_behavior/outputs
python -m pytest -q research/17_a10_behavior/tests
```

Omit `--benchmark-dir` to analyze one run. The tool reads completed three-asset V2 portfolios and their resolved configurations. All writes go to the requested output directory. Running the command again replaces the generated files of the same name.

The initial NAV point uses `summary.csv` fields `inception_date` and `weekly_path_start_nav`. Hide it with `--no-inception`. Drawdown always includes initial NAV when computing the running maximum. To export the performance chart to `overview.png`, install a Kaleido version compatible with the installed Plotly and add `--png`. Kaleido is optional.

## Reading the dashboard

- **Performance.** Weekly NAV comes from each run's own dated series. A star marks after-tax terminal wealth at the last week, outside the return and drawdown paths. Active execution markers list every transaction in the indicated week. The supplied passive run has the same 60/30/10 targets and zero signal sale fractions. It can still trade for rebalancing, payments and liquidation.
- **Signals.** Quotes, moving averages, bands and confirmation markers use `available_at`. Each hover retains the original `week_key`. The last BTC signal observation is available on Sunday 2026-08-02 for the portfolio week ending Friday 2026-07-31. Shading follows `effective_state` from the portfolio week key. The lower strip places booked transactions at their execution week, independently of the price axis. A linked signal quote is an observation used for the decision. Execution prices and intraday timestamps are unavailable in the trade log.
- **Gold.** Expand the gold section to inspect its nine confirmations. Its zero sale fraction produced no signal trades. The remaining gold transactions can be inspected individually.
- **Composition.** Each stacked series uses one of the seven `value_*` balances divided by `nav_end`. Click a strategic target in the legend to display it. Sleeve weights before and after a rebalance include the asset's RF reserve. For example, after the March 2026 correction the BTC sleeve target was 10%, with zero BTC market exposure.
- **Rebalancing.** Trigger and actual execution weeks come from `trigger_source_week` and `week_key`. Each card shows the recorded maximum deviation, sleeve weights, trades, RF transfers, commissions and slippage. Related trades match the execution week, weekly phase and recorded rebalance reason. Related RF transfers match the same week and phase plus that reason or its underscore-prefixed detail.
- **Explorer.** Date controls above the charts set their shared range. Drag across a chart to zoom, use *Pełny okres* to reset and click legends to toggle series. Table filters act on execution week, asset, side and source reason. Clicking a transaction's date focuses an eight-week window on all charts.

## Sources and exports

The active run supplies `weekly_portfolio.csv`, `summary.csv`, `terminal_settlement.json`, `config_resolved.yaml`, `signals.csv`, `trades.csv`, `rebalance_events.csv` and `rf_transfers.csv`. The optional comparison uses the first four files. The engine, raw prices and strategy code are outside this tool's dependencies.

| File | Contents |
| --- | --- |
| [dashboard.html](outputs/dashboard.html) | Standalone Polish-language dashboard with eight linked plots, rebalance details and transaction explorer |
| [transaction_events.csv](outputs/transaction_events.csv) | One row per active source trade in original order, including both phases, all original fields, event ID, description, classification and confirmation evidence |
| [rebalance_details.csv](outputs/rebalance_details.csv) | Original rebalance fields and two JSON-array columns for associated trades and RF transfers. Event IDs link to the transaction export |
| [analysis_summary.json](outputs/analysis_summary.json) | Absolute source directories, SHA-256 of every file read, effective dates, strategy settings, NAV reconciliation, validation results and event counts |

The loader checks mandatory fields, weekly coverage, accounting identity, terminal values, phase counts, uniqueness of the asset/week signal key and confirmation availability at execution. It links `(asset, confirm_week)` only to a row with `confirmed_signal=true`. Header-only transaction, rebalance and transfer files represent empty logs. Unknown reasons keep their source text and receive the `unknown` classification, an explorer entry and a summary warning. The A10 reference check additionally records mismatches and makes the CLI exit nonzero after writing the diagnostic outputs. Missing columns and broken accounting or signal links stop generation.

## A10 reference

The supplied run has 448 portfolio weeks, 1,344 signal records, 28 confirmations and two rebalances. Its 30 weekly transactions comprise 10 exits, nine reentries, five rebalance trades and six payment sales. Two additional terminal liquidations are recorded on the final date. Final weekly NAV is PLN 3,382,761.39 and wealth after settlement is PLN 3,097,589.94.
