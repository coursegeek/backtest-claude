"""Read-only interpretation of the weekly Backtest V2 audit files."""
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path

import pandas as pd
import yaml


ASSETS = ("stocks", "gold", "btc")
SLEEVES = (*ASSETS, "rf")
COMPONENTS = (*ASSETS, "rf_base", *(f"rf_reserve_{asset}" for asset in ASSETS))
SIGNAL_FIELDS = ["available_at", "price", "sma", "lower_band", "upper_band", "confirmed_state",
                 "scheduled_execution_week"]
TRADE_FIELDS = ("week_key asset side reason gross_traded_value transaction_cost slippage "
                "asset_value_before asset_value_after reserve_before reserve_after realized_gain "
                "confirm_week nominal_execution_week phase").split()
REASONS = {
    "signal_exit": ("strategy_signal", "Wyjście na sygnał"),
    "signal_reentry": ("strategy_signal", "Powrót na sygnał"),
    "band_rebalance": ("strategy_rebalance", "Korekta wag"),
    "walk_forward_rebalance": ("strategy_rebalance", "Zmiana wag walk-forward"),
    "sell_to_pay": ("payment", "Sprzedaż na pokrycie płatności"),
    "terminal_liquidation": ("settlement", "Likwidacja końcowa"),
}
A10_NAME = "FIXED_A_defensive_BTC10"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def columns(actual, expected, source):
    missing = sorted(set(expected) - set(actual))
    require(not missing, f"{source}: missing mandatory fields: {', '.join(missing)}")


class Source:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.hashes = {}

    def read(self, name):
        data = (self.path / name).read_bytes()
        self.hashes[name] = hashlib.sha256(data).hexdigest()
        return BytesIO(data)

    def csv(self, name, fields):
        frame = pd.read_csv(self.read(name), dtype=str, keep_default_na=False)
        columns(frame, fields, self.path / name)
        return frame

    def metadata(self):
        return {"path": str(self.path), "sha256": self.hashes}


def numbers(frame, fields, source, nullable=()):
    for field in fields:
        try:
            values = pd.to_numeric(frame[field].where(frame[field].ne("")), errors="raise")
            valid = values.dropna().map(math.isfinite).all()
            require(valid and (field in nullable or values.notna().all()), "missing or nonfinite")
            frame[field] = values
        except ValueError as exc:
            raise ValueError(f"{source}.{field}: invalid numeric value ({exc})") from exc


def dates(frame, fields, nullable=()):
    for field in fields:
        values = frame[field]
        if field in nullable:
            values = values[values != ""]
        require(values.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all(), f"Invalid ISO date in {field}")
        pd.to_datetime(values, format="%Y-%m-%d", errors="raise")


def close(left, right):
    return math.isclose(left, right, rel_tol=1e-10, abs_tol=1e-6)


@dataclass
class Portfolio:
    source: Source
    weekly: pd.DataFrame
    summary: dict
    terminal: dict
    config: dict
    identity_error: float


def load_portfolio(path, detailed=True):
    source = Source(path)
    weekly = source.csv("weekly_portfolio.csv", ["week_key", "nav_end"])
    needed = ["run_name", "inception_date", "weekly_path_start_nav", "weeks", "pre_terminal_nav",
              "after_tax_terminal_wealth", "trade_count", "terminal_trade_count"]
    table = source.csv("summary.csv", needed)
    require(len(table) == 1, "summary.csv: expected one run")
    dates(table, ["inception_date"])
    summary = table.iloc[0].to_dict()
    values = [f"value_{component}" for component in COMPONENTS]
    targets = [f"target_{s}" for s in SLEEVES]
    for asset in SLEEVES:
        target = f"target_{asset}"
        if summary.get(target) and float(summary[target]) == 0:
            if target not in weekly:
                weekly[target] = 0.0  # Fixed target explicitly supplied by the summary.
            if not pd.to_numeric(weekly[target]).any() and asset in ASSETS:
                for field in (f"value_{asset}", f"value_rf_reserve_{asset}"):
                    if field not in weekly:
                        values.remove(field)
    columns(weekly, [*values, *targets], "weekly_portfolio.csv")
    dates(weekly, ["week_key"])
    weekly = weekly.sort_values("week_key").reset_index(drop=True)
    require(len(weekly) and weekly.week_key.is_unique, "Expected distinct weekly portfolio observations")
    numbers(weekly, ["nav_end", *values, *targets], "weekly_portfolio.csv")
    require((weekly.nav_end > 0).all(), "nav_end must be positive for exposure and drawdown")
    error = (weekly[values].sum(axis=1) - weekly.nav_end).abs()
    require((error <= 1e-6 + weekly.nav_end * 1e-10).all(), "Asset and RF values do not sum to NAV")
    for comp in COMPONENTS:
        if f"value_{comp}" not in weekly:
            continue
        weekly[f"exposure_{comp}"] = weekly[f"value_{comp}"] / weekly.nav_end

    terminal = json.load(source.read("terminal_settlement.json"))
    columns(terminal, ["pre_terminal_nav", "after_tax_terminal_wealth", "last_week"], "terminal_settlement.json")
    require(len(weekly) == int(summary["weeks"]), "summary.csv: weekly count mismatch")
    require(weekly.week_key.iloc[-1] == terminal["last_week"], "Terminal week mismatch")
    require(close(weekly.nav_end.iloc[-1], float(terminal["pre_terminal_nav"])) and
            close(float(summary["pre_terminal_nav"]), float(terminal["pre_terminal_nav"])) and
            close(float(summary["after_tax_terminal_wealth"]), float(terminal["after_tax_terminal_wealth"])),
            "Final NAV or after-tax wealth mismatch between portfolio, summary and settlement")
    config = yaml.safe_load(source.read("config_resolved.yaml"))
    columns(config, ["allocation", "portfolio", "signal", "signals", "tax"], "config_resolved.yaml")
    if detailed:
        columns(summary, [f"signal_{a}_{f}" for a in ASSETS if weekly[f"target_{a}"].gt(0).any()
                          for f in ("ma", "threshold_off", "threshold_on", "sell_fraction")], "summary.csv")
    return Portfolio(source, weekly, summary, terminal, config, float(error.max()))


def load_signals(portfolio):
    signals = portfolio.source.csv("signals.csv", ["week_key", "asset", "confirmed_signal", "effective_state",
                                                  *SIGNAL_FIELDS])
    dates(signals, ["week_key", "available_at", "scheduled_execution_week"], ["scheduled_execution_week"])
    assets = set(signals.asset)
    held = {a for a in ASSETS if portfolio.weekly["target_" + a].gt(0).any()}
    require(held <= assets <= set(ASSETS), "signals.csv: missing or unknown asset")
    expected = pd.MultiIndex.from_product([sorted(assets), portfolio.weekly.week_key])
    keys = pd.MultiIndex.from_frame(signals[["asset", "week_key"]])
    require(keys.is_unique and not len(expected.difference(keys)) and not len(keys.difference(expected)),
            "signals.csv: expected one observation per asset and portfolio week")
    flag = signals.confirmed_signal.str.lower()
    require(flag.isin(["true", "false"]).all(), "Invalid confirmed_signal")
    signals["confirmed_signal"] = flag == "true"
    numbers(signals, ["price", "sma", "lower_band", "upper_band"], "signals.csv",
            nullable=["sma", "lower_band", "upper_band"])
    return signals.sort_values(["asset", "week_key"]).reset_index(drop=True)


def link_events(portfolio, signals):
    # Keep every original field as source text in the event CSV, including blank values.
    trades = portfolio.source.csv("trades.csv", TRADE_FIELDS)
    dates(trades, ["week_key", "confirm_week", "nominal_execution_week"], ["confirm_week", "nominal_execution_week"])
    numbers(trades.copy(), ["gross_traded_value", "transaction_cost", "slippage", "asset_value_before",
                            "asset_value_after", "reserve_before", "reserve_after", "realized_gain"],
            "trades.csv", nullable=["realized_gain"])
    require(trades.week_key.isin(portfolio.weekly.week_key).all() and trades.asset.isin(ASSETS).all(),
            "Trade has unknown week or asset")
    require(trades.phase.isin(["weekly", "terminal"]).all(), "Unknown transaction phase")
    require((trades.loc[trades.phase == "terminal", "week_key"] == portfolio.terminal["last_week"]).all(),
            "Terminal transaction outside settlement week")
    trades["event_id"] = [f"T{i:04d}" for i in range(1, len(trades) + 1)]
    trades["execution_week"] = trades.week_key
    trades["classification"] = trades.reason.map({k: v[0] for k, v in REASONS.items()}).fillna("unknown")
    trades["description"] = trades.reason.map({k: v[1] for k, v in REASONS.items()}).fillna("Nieznany powód")
    confirmed = signals.loc[signals.confirmed_signal, ["asset", "week_key", *SIGNAL_FIELDS]]
    confirmed = confirmed.rename(columns={"week_key": "confirm_week", **{k: f"signal_{k}" for k in SIGNAL_FIELDS}})
    events = trades.merge(confirmed, on=["asset", "confirm_week"], how="left", validate="many_to_one", sort=False)
    linked = events.signal_available_at.notna()
    require((linked == events.confirm_week.ne("")).all() and
            linked[events.classification == "strategy_signal"].all(),
            "Missing confirmed signal for (asset, confirm_week)")
    require((events.loc[linked, "signal_available_at"] <= events.loc[linked, "execution_week"]).all(),
            "Execution before signal availability")
    for reason, side, phase, state in [
        ("signal_exit", "sell", "weekly", "RISK_OFF"), ("signal_reentry", "buy", "weekly", "RISK_ON"),
        ("sell_to_pay", "sell", "weekly", None), ("terminal_liquidation", "sell", "terminal", None),
        ("band_rebalance", None, "weekly", None),
    ]:
        rows = events[events.reason == reason]
        require((rows.phase == phase).all() and (side is None or (rows.side == side).all()) and
                (state is None or (rows.signal_confirmed_state == state).all()), f"Inconsistent {reason} record")
    for phase, field in [("weekly", "trade_count"), ("terminal", "terminal_trade_count")]:
        require((events.phase == phase).sum() == int(portfolio.summary[field]), f"{phase} trade count mismatch")
    return events


def rebalance_details(portfolio, events):
    weights = [f"weight_{when}_{s}" for when in ["before", "after"] for s in SLEEVES]
    rebalances = portfolio.source.csv("rebalance_events.csv", ["week_key", "trigger_source_week", "reason",
                                     "nominal_execution_week", "max_deviation", "transaction_costs", "slippage", *weights])
    transfers = portfolio.source.csv("rf_transfers.csv", ["week_key", "phase", "reason", "source", "destination", "amount"])
    numbers(rebalances, ["max_deviation", "transaction_costs", "slippage", *weights], "rebalance_events.csv",
            nullable=["max_deviation"])
    require(rebalances.loc[rebalances.reason != "walk_forward_rebalance", "max_deviation"].notna().all(),
            "Missing deviation for a band rebalance")
    dates(rebalances, ["week_key", "trigger_source_week", "nominal_execution_week"], ["trigger_source_week", "nominal_execution_week"])
    require(rebalances.week_key.is_unique, "Ambiguous rebalance execution week")
    related_trades, related_transfers = [], []
    for row in rebalances.itertuples():
        trades = events[(events.week_key == row.week_key) & (events.phase == "weekly") & (events.reason == row.reason)]
        rf = transfers[(transfers.week_key == row.week_key) & (transfers.phase == "weekly") &
                       (transfers.reason.eq(row.reason) | transfers.reason.str.startswith(row.reason + "_"))]
        related_trades.append(json.dumps(trades[["event_id", *TRADE_FIELDS]].to_dict("records"), ensure_ascii=False))
        related_transfers.append(json.dumps(rf.to_dict("records"), ensure_ascii=False))
    rebalances["related_transactions"] = related_trades
    rebalances["related_rf_transfers"] = related_transfers
    return rebalances


def provenance(p):
    return {**p.source.metadata(), "run_name": p.summary["run_name"],
            "date_range": [p.weekly.week_key.iloc[0], p.weekly.week_key.iloc[-1]],
            "inception_date": p.summary["inception_date"], "final_weekly_nav": float(p.weekly.nav_end.iloc[-1]),
            "after_tax_terminal_wealth": float(p.terminal["after_tax_terminal_wealth"]),
            "strategy_parameters": {k: p.config[k] for k in ("allocation", "portfolio", "signal", "signals", "tax")},
            "effective_signals": {k: v for k, v in p.summary.items() if k.startswith("signal_")},
            "max_nav_identity_error": p.identity_error}


def analyze(run_dir, benchmark_dir=None):
    portfolio = load_portfolio(run_dir)
    benchmark = load_portfolio(benchmark_dir, detailed=False) if benchmark_dir else None
    signals = load_signals(portfolio)
    events = link_events(portfolio, signals)
    rebalances = rebalance_details(portfolio, events)
    unknown = sorted(events.loc[events.classification == "unknown", "reason"].unique())
    counts = {"weekly_observations": len(portfolio.weekly), "signal_observations": len(signals),
              "confirmations": int(signals.confirmed_signal.sum()), "weekly_transactions": int((events.phase == "weekly").sum()),
              "terminal_transactions": int((events.phase == "terminal").sum()), "rebalances": len(rebalances),
              "by_reason": events.reason.value_counts().to_dict()}
    checks = {"portfolio_identity": "pass", "summary_reconciliation": "pass",
              "signal_coverage": "pass", "trade_count_reconciliation": "pass",
              "confirmation_links": int(events.signal_available_at.notna().sum()),
              "preserved_transaction_rows": len(events), "unknown_reasons": unknown}
    if (portfolio.summary["run_name"] == A10_NAME and portfolio.summary["inception_date"] == "2017-12-29"
            and portfolio.terminal["last_week"] == "2026-07-31"):
        expected = {"weekly_observations": 448, "signal_observations": 1344, "weekly_transactions": 30,
                    "terminal_transactions": 2, "rebalances": 2, "signal_exit": 10, "signal_reentry": 9,
                    "band_rebalance": 5, "sell_to_pay": 6, "terminal_liquidation": 2,
                    "final_weekly_nav": 3382761.39, "after_tax_terminal_wealth": 3097589.94}
        observed = {**counts, **counts["by_reason"], "final_weekly_nav": portfolio.weekly.nav_end.iloc[-1],
                    "after_tax_terminal_wealth": portfolio.terminal["after_tax_terminal_wealth"]}
        mismatches = {k: {"expected": v, "actual": observed.get(k, 0)} for k, v in expected.items()
                      if abs(observed.get(k, 0) - v) >= .01}
        checks["a10_reference"] = "fail" if mismatches else "pass"
        checks["a10_mismatches"] = mismatches
    summary = {"active": provenance(portfolio), "benchmark": provenance(benchmark) if benchmark else None,
               "event_counts": counts, "validation": checks}
    return portfolio, benchmark, signals, events, rebalances, summary
