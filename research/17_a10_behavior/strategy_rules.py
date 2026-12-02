"""Presentation evidence for an individual saved result. Does not participate in matching."""
import math

from behavior_data import ASSETS


# Grid update keys use configuration spelling. Result rows use reporting spelling.
FIELDS = {"ma": "ma_length", "threshold_off": "threshold_off", "threshold_on": "threshold_on",
          "confirm_off": "confirm_off_weeks", "confirm_on": "confirm_on_weeks", "delay": "delay_weeks",
          "sell_fraction": "sell_fraction", "risk_off_action": "risk_off_action", "risk_off_target": "risk_off_target"}


def first(*values):
    return next((v for v in values if v is not None and v != ""), None)


def numeric(value):
    if value in ("", None):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def documented_updates(scan, row, point):
    """Row scan columns can identify an override even when its manifest is absent."""
    updates = dict(point.get("updates", {}))
    parameter = first(row.get("scanned_parameter"), scan.get("scanned_parameter"))
    value = row.get("scanned_value")
    if parameter and value not in (None, ""):
        if parameter.endswith(".threshold_off=threshold_on"):
            prefix = parameter.rsplit(".", 1)[0]
            updates.update({f"{prefix}.threshold_off": value, f"{prefix}.threshold_on": value})
        else:
            updates[parameter] = value
    return updates


def signal_profile(row, asset, updates, config):
    result = {}
    for key, setting in FIELDS.items():
        value = first(row.get(f"signal_{asset}_{key}"), updates.get(f"signals.{asset}.{setting}"))
        if key == "risk_off_target" and value is None:
            # Destination has no standard summary column. Only use an explicitly saved,
            # unambiguous destination (resolved YAML does not retain CLI layer provenance).
            destinations = {source[setting] for source in (config.get("signals", {}).get(asset, {}),
                            config.get("signal", {}), config.get("signals", {}).get("default", {}))
                            if source.get(setting)}
            if len(destinations) == 1:
                value = destinations.pop()
        result[key] = value if key in ("risk_off_action", "risk_off_target") else numeric(value)
    return result


def window_parameters(window, candidate, assets):
    # The window export abbreviates OFF thresholds and confirmations. Only the
    # matched candidate independently reports the corresponding ON settings.
    effective = dict(candidate)
    for field, column in (("ma", "ma"), ("threshold_off", "threshold"), ("confirm_off", "confirmation"),
                          ("delay", "delay"), ("sell_fraction", "sell_fraction")):
        raw = window.get("selected_" + column)
        recorded = "" if raw is None else str(raw)
        by_asset = dict(part.split("=", 1) for part in recorded.split("|") if "=" in part)
        for asset in assets:
            value = by_asset.get(asset) if by_asset else recorded
            key = f"signal_{asset}_{field}"
            effective[key] = first(effective.get(key), value)
    return effective


def strategy_rules(item, row, config, scan, optimization, windows, selected_rows):
    walk = item["allocation_mode"] == "walk-forward"
    grid = item["file"] == "grid_results.csv"
    point = next((p for p in scan.get("grid_points", []) if str(p["grid_index"]) == row.get("grid_index")), {}) if grid else {}
    updates = documented_updates(scan, row, point) if grid else {}
    profiles = {a: [] for a in ASSETS if any(item["weights"][a])}
    policies = []
    periods = []

    def add_window(effective, selection=None):
        membership = {}
        for asset, variants in profiles.items():
            if selection:
                weight = numeric(first(selection.get("selected_weight_" + asset), effective.get("target_" + asset),
                                       effective.get("weight_" + asset)))
                if weight is None or weight <= 0:
                    continue
            profile = signal_profile(effective, asset, updates, config)
            if profile not in variants:
                variants.append(profile)
            membership[asset] = variants.index(profile)
        policy = [first(effective.get("rebalance_mode"), (selection or {}).get("selected_rebalance_mode"),
                        updates.get("portfolio.rebalance")),
                  numeric(first(effective.get("rebalance_band_pp"), (selection or {}).get("selected_rebalance_band_pp"),
                                updates.get("portfolio.rebalance_band_pp")))]
        if policy not in policies:
            policies.append(policy)
        if selection:
            periods.append(dict(start=selection.get("test_start"), end=selection.get("actual_oos_end"),
                                profiles=membership, policy=policies.index(policy)))

    if walk:
        for window in windows:
            key = (window["window_id"], window["selected_grid_index"])
            effective = window_parameters(window, selected_rows.get(key, {}), profiles)
            add_window(effective, window)
        if not windows:
            add_window({})
    else:
        add_window(row)

    scan_data = None
    if grid:
        weights_scan = optimization.get("weight_grid") is not None
        scan_data = dict(index=row.get("grid_index"), kind=first(row.get("scan_type"), scan.get("scan_type"),
                         "weights" if weights_scan else None), parameter=first(row.get("scanned_parameter"),
                         scan.get("scanned_parameter"), "weights" if weights_scan else None),
                         value=first(row.get("scanned_value"), point.get("value")), updates=updates)

    optimizer = config.get("optimizer", {}) if row.get("optimization_mode") else {}
    opt = None
    if row.get("optimization_mode") or optimization:
        opt = dict(objective=first(row.get("objective"), optimization.get("objective"), optimizer.get("objective")),
                   limit=numeric(first(row.get("max_drawdown_limit"), optimization.get("max_drawdown_limit"),
                                       optimizer.get("max_drawdown_limit"))),
                   limit_recorded="max_drawdown_limit" in optimization or "max_drawdown_limit" in optimizer)
        if walk:
            for field in ("train_years", "test_years", "step_years"):
                opt[field] = numeric(first(row.get(field), optimization.get(field), optimizer.get(field)))
    return dict(profiles=profiles, weights=item["weights"], allocation_mode=item["allocation_mode"],
                rebalance=policies, periods=periods,
                initial=first(row.get("signal_initial_state"), config.get("signal", {}).get("initial_state")),
                frequency=first(row.get("signal_frequency"), config.get("engine", {}).get("frequency")),
                costs=item["costs"], scan=scan_data, optimization=opt, name=item["name"])
