"""Resolve intervention settings against saved evidence. Never invoke a simulation."""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
import math
import re
from pathlib import Path
import sys

import yaml

from attribution import REVIEWED_ENGINE, require, reviewed_revision
from behavior_data import ASSETS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "work"))
from src.allocation import strategic_targets
from src.config import ResolvedConfig, flatten, set_path
from src.errors import BacktestError
from src.scans import resolve_scan
from src.optimizer import build_weight_grid
from src.app import prepare_run, prepared_input_sha256

EVIDENCE_ERRORS = (ValueError, KeyError, TypeError, OSError, IndexError, BacktestError, yaml.YAMLError)


def grid_manifest(directory):
    return directory/("scan_manifest.json" if (directory/"scan_manifest.json").is_file() else "optimizer_manifest.json")


def asset_fraction(record, asset):
    weight = record["allocation"][asset]
    require(weight is not None and math.isfinite(weight) and 0 <= weight <= 1, "Nieznana waga: "+asset)
    if weight == 0:
        return None
    settings = record["signals"][asset]
    require(settings.get("risk_off_action") == "sell_fraction_current", "Nieznana lub nieobsługiwana akcja: "+asset)
    value = settings.get("sell_fraction")
    require(value is not None and value != "" and 0 <= float(value) <= 1, "Nieznana frakcja sprzedaży: "+asset)
    return float(value)


def component_settings(record):
    require(not record["dynamic"] and record["allocation_mode"] == "fixed", "Wymagana stała alokacja.")
    return {a:v for a in ASSETS if (v := asset_fraction(record,a)) is not None}


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


class ConfigEvidence:
    """Caches shared scan bases, manifests and source-file hashes within one build."""
    def __init__(self):
        self.document = lru_cache(maxsize=None)(self._document)
        self.file_hash = lru_cache(maxsize=None)(lambda path: sha256(path.read_bytes()).hexdigest())
        self.scan = lru_cache(maxsize=None)(self._scan)

    @staticmethod
    def _document(path):
        text = path.read_text()
        return yaml.safe_load(text) if path.suffix == ".yaml" else json.loads(text)

    def _scan(self, directory):
        base = self.document(directory/"config_resolved.yaml")
        scan = self.document(grid_manifest(directory))
        manifest = self.document(directory/"data_manifest.json")
        require(scan["code_version"] == manifest["code_version"] and scan["shared_input"] is True
                and scan["checks"] and all(v is True for v in scan["checks"].values())
                and re.fullmatch("[a-f0-9]{64}",scan["prepared_input_sha256"])
                and scan["prepared_input_sha256"] == manifest["prepared_input_sha256"], "Niespójny manifest skanu.")
        view = {k:v for k,v in flatten(base).items() if not k.startswith(("report.","config.","performance.","metrics.rolling_"))}
        require(digest(view) == scan["base_strategy_sha256"], "Niezgodny skrót konfiguracji bazowej siatki.")
        require(scan["sources"] == [{k:s[k] for k in ("role","path","sha256")}
                for s in sorted(manifest["sources"],key=lambda src:src["role"])], "Niezgodne źródła siatki.")
        if scan["command"] == "optimize":
            require(scan["mode"] == "in-sample" and base["optimizer"]["parameters"] == ["weights"],
                    "Nieobsługiwane wymiary optymalizacji.")
            candidates, grid = build_weight_grid(ResolvedConfig("optimize",base))
            require(scan["weight_grid"] == grid and len(candidates) == scan["raw_grid_points"],
                    "Niepotwierdzona siatka wag.")
            return {c.grid_index: {"updates":{"allocation.targets":c.targets}} for c in candidates if c.weight_valid}
        spec = resolve_scan(ResolvedConfig(base["config"]["command"], base))
        points = [dict(grid_index=p.grid_index, value=p.value, updates=dict(p.updates)) for p in spec.points]
        require(points == scan["grid_points"] and spec.parameter == scan["scanned_parameter"], "Niespójne nadpisania siatki.")
        return {p["grid_index"]:p for p in points}

    def effective(self, directory, r):
        config = deepcopy(self.document(directory/"config_resolved.yaml"))
        manifest = self.document(directory/"data_manifest.json")
        version = manifest["code_version"]
        require(version.get("working_tree_dirty") is False and reviewed_revision(version.get("git_commit"))
                and manifest["spec_version"] == r["reported"].get("spec_version") == REVIEWED_ENGINE["spec_version"],
                "Niezweryfikowana rewizja silnika, wersja specyfikacji lub niezapisane zmiany.")
        if r["file"] == "grid_results.csv":
            grid = self.document(grid_manifest(directory))
            require([grid["effective_first_week"],grid["effective_last_week"],grid["weeks"]] ==
                    [r["reported"]["effective_first_week"],r["reported"]["effective_last_week"],int(r["reported"]["weeks"])],
                    "Niepotwierdzony kalendarz punktu siatki.")
            point = self.scan(directory)[int(r["grid_index"])]
            require(r["grid_status"] == "ok", "Niepotwierdzony wynik siatki.")
            if "value" in point:
                require(float(r["reported"]["scanned_value"]) == point["value"], "Niezgodna wartość punktu siatki.")
            for key, value in point["updates"].items():
                set_path(config, key, value)
        else:
            require(config["config"]["command"] == "run", "Brak pełnej konfiguracji polecenia run.")
        config.pop("config")
        resolved = ResolvedConfig("run", config)
        require(resolved.data == config, "Niepełna zapisana konfiguracja. Odtworzenie wymagałoby wartości domyślnych.")
        require(strategic_targets(resolved) == r["allocation"], "Niezgodność wag strategicznych.")
        require(config["run"]["as_of_date"] == manifest["as_of_date"] and config["run"]["as_of_date"],
                "Nieznana data dostępności danych.")
        portfolio = config["portfolio"]
        require([portfolio["rebalance"],portfolio["rebalance_band_pp"]] == r["rebalance"]
                and [portfolio["transaction_cost_bps"],portfolio["slippage_bps"]] == r["costs"]
                and portfolio["initial_capital_pln"] == r["capital"] and config["tax"]["profile"] == r["tax"]
                and config["signal"]["initial_state"] == r["reported"]["signal_initial_state"],
                "Niezgodna konfiguracja portfela, sygnałów lub podatków.")
        for asset in component_settings(r):
            params = resolved.signal_params(asset)
            for field in ("ma","threshold_off","threshold_on","confirm_off","confirm_on","delay","sell_fraction","risk_off_action"):
                reported = r["signals"][asset][field]
                require(getattr(params,field) == (reported if field == "risk_off_action" else float(reported)),
                        f"Niezgodny parametr efektywny {asset}.{field}")
        require(manifest["sources"], "Brak źródeł rynkowych.")
        for source in manifest["sources"]:
            require(self.file_hash(Path(source["path"])) == source["sha256"], "Niezgodny plik źródłowy: "+source["path"])
        return config

    def verify_prepared(self, directory, r, config):
        prepared = prepare_run(ResolvedConfig("run", config))
        data = self.document(directory/"data_manifest.json")
        actual = sorted((p.role,p.path,p.sha256) for p in prepared.provenances)
        require(actual == sorted((s["role"],s["path"],s["sha256"]) for s in data["sources"]),
                "Konfiguracja odczytuje inne źródła rynkowe.")
        dates = [d.isoformat() for d in prepared.inputs.weeks]
        require([dates[0],dates[-1],len(dates)] == [r["reported"]["effective_first_week"],
                r["reported"]["effective_last_week"],int(r["reported"]["weeks"])], "Inny kalendarz efektywny.")
        if r["file"] == "grid_results.csv":
            require(prepared_input_sha256(prepared) == data["prepared_input_sha256"],
                    "Samodzielny run daje inne wejście lub kalendarz niż siatka.")
        else:
            from research_inventory import read_rows
            require(dates == [w["week_key"] for w in read_rows(directory/"weekly_portfolio.csv")],
                    "Inny kalendarz tygodniowy.")

    def anchor_key(self, directory, record, config):
        """Recognize a fully audited reproduction of the SAME active result, including outcome."""
        cfg = deepcopy(config)
        for k in ("output_dir","run_name"):
            cfg["report"].pop(k,None)
        manifest = self.document(directory/"data_manifest.json")
        metrics = record["metrics"]
        for a,v in component_settings(record).items():
            cfg["signals"][a]["sell_fraction"] = v
        return digest([cfg, manifest["sources"], record["period"], record["reported"]["weeks"],
                       {k:metrics[k] for k in ("after_tax_cagr","after_tax_max_drawdown","after_tax_terminal_wealth",
                                               "after_tax_sharpe","after_tax_calmar","pre_terminal_nav")}])
