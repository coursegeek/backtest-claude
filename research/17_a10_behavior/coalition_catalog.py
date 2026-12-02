"""Index saved counterfactuals once, then validate each complete set against its passive path."""
from collections import defaultdict
from copy import deepcopy
import json
import re

from attribution import REVIEWED_ENGINE, analyze_set, coalition_key, coalitions, load_variant, require
from coalition_evidence import ConfigEvidence, EVIDENCE_ERRORS, asset_fraction, component_settings, digest, grid_manifest
from research_inventory import read_rows

STATUS = {"complete":"Komplet danych – analiza dostępna","missing":"Brakujące symulacje",
          "summary":"Tylko metryki","partial":"Częściowa dokumentacja","inactive":"Brak aktywnych sygnałów",
          "dynamic":"Strategia dynamiczna – osobna metodologia","invalid":"Niezgodne lub niepełne dane"}


def reference(r):
    return {"id":r["id"], "source":r["source"]}


def definition(r, fractions):
    enabled = {a:v for a,v in fractions.items() if v}
    return dict(id=r["id"], label=r["curated"] or r["name"], components=list(enabled), enabled_fractions=enabled,
                weights=r["allocation"], rebalance=r["rebalance"], engine=REVIEWED_ENGINE,
                variants={coalition_key(enabled):reference(r)})


def signature(mapping):
    return tuple(sorted(mapping.items()))


def mask_fractions(fractions, group):
    return {a: v if a in group else 0 for a,v in fractions.items()}


def settings_key(config, manifest, record, fractions):
    base = deepcopy(config)
    for a in fractions:
        base["signals"][a].pop("sell_fraction",None)
    for k in ("run_name","output_dir"):
        base["report"].pop(k,None)
    reported = record["reported"]
    common = {k:v for k,v in reported.items() if k.startswith("applied_") or k in
              ("inception_date","effective_first_week","effective_last_week","weeks","weekly_path_start_nav",
               "investable_initial_capital","initial_capital","tax_profile","signal_initial_state")}
    return digest([base,manifest["sources"],common])


def market_key(dates, returns):
    return digest([dates,returns])


def build_catalog(root, records):
    by_id = {r["id"]:r for r in records}
    config_reader = ConfigEvidence()
    evidence, configs, analyses, states, fingerprints = {}, {}, {}, {}, {}
    pool, anchors, scalar_pool = defaultdict(list), defaultdict(list), defaultdict(list)
    anchor_keys, scalar_keys, checksums = {}, {}, {}
    comparable = defaultdict(list)
    policies, market_keys = {}, {}
    full_policies, grid_proofs = defaultdict(list), {}

    for r in records:
        rid = r["id"]
        state = states[rid] = dict(status="invalid", fractions={}, components=[], required=[], available={},
                                   missing=[], warnings=[], generate=False, scalar_candidates={})
        if r["dynamic"]:
            state.update(status="dynamic", warnings=["Zmiana sygnału może zmienić alokację wybraną podczas treningu."])
            continue
        try:
            fractions = component_settings(r)
            spec = definition(r, fractions)
            components = spec["components"]
            masks = list(coalitions(components)) if components else []
            state.update(fractions=fractions, components=components, required=masks, missing=masks.copy())
            if not components:
                state["status"] = "inactive"
            directory = root/r["source"]
            cfg = config_reader.effective(directory, r)
            configs[rid] = cfg
            anchor_keys[rid] = config_reader.anchor_key(directory,r,cfg)
            manifest = config_reader.document(directory/"data_manifest.json")
            policies[rid] = settings_key(cfg,manifest,r,fractions)
            if r["detail"] == "full":
                data = load_variant(root,spec,coalition_key(components),by_id)
                evidence[rid] = data
                checksums[rid] = {name:digest(value) for name,value in data[1].items()}
                fingerprints[rid] = digest(checksums[rid])
                comparable[r["period"], signature(r["allocation"]),r["scenario"]].append(rid)
                pool[fingerprints[rid],signature(fractions)].append(rid)
                anchors[anchor_keys[rid]].append(rid)
                full_policies[policies[rid],signature(fractions)].append(rid)
                market_keys[rid] = market_key(data[1]["weekly calendar"],data[1]["weekly market returns"])
            if r["file"] == "grid_results.csv" or r["detail"] == "partial":
                if r["file"] == "grid_results.csv":
                    input_key = manifest["prepared_input_sha256"]
                else:
                    rows = read_rows(directory/"weekly_portfolio.csv")
                    returns = [[w[k] for k in ("return_stocks","return_gold","return_btc","return_rf","dividend_return")]
                               for w in rows]
                    input_key = market_keys[rid] = market_key([w["week_key"] for w in rows],returns)
                scalar_keys[rid] = (policies[rid],input_key)
                scalar_pool[scalar_keys[rid],signature(fractions)].append(rid)
            state["status"] = "missing" if components else "inactive"
        except EVIDENCE_ERRORS as exc:
            state["warnings"].append(str(exc))
            if not state["fractions"] and r["allocation_mode"] == "fixed":
                for asset in r["signals"]:
                    try:
                        value = asset_fraction(r,asset)
                    except (ValueError,TypeError,KeyError):
                        continue
                    if value is not None:
                        state["fractions"][asset] = value
            if r["detail"] == "summary" and state["required"]:
                state["status"] = "summary"
            continue

    for r in records:
        rid = r["id"]
        state = states[rid]
        if state["status"] != "missing":
            continue
        fractions = state["fractions"]
        masks = coalitions(state["components"])
        reproductions = sorted(anchors.get(anchor_keys[rid],[]),key=lambda i:(by_id[i]["experiment"] != r["experiment"],by_id[i]["source"],i))
        host = rid if rid in evidence else None
        if not host and reproductions:
            # Prove the active replay against the original archived path or prepared grid input.
            for candidate in reproductions:
                if r["detail"] == "partial":
                    matches = (config_reader.file_hash(root/r["source"]/"weekly_portfolio.csv")
                               == evidence[candidate][0]["source_files_sha256"]["weekly_portfolio.csv"])
                elif r["file"] == "grid_results.csv":
                    try:
                        config_reader.verify_prepared(root/r["source"],r,configs[candidate])
                        matches = True
                    except EVIDENCE_ERRORS as exc:
                        state["warnings"].append(str(exc))
                        matches = False
                else:
                    matches = False
                if matches:
                    host = candidate
                    break

        for key, group in masks.items():
            sales = signature(mask_fractions(fractions, group))
            if rid in scalar_keys:
                matches = scalar_pool[scalar_keys[rid],sales]
                if matches:
                    state["scalar_candidates"][key] = sorted(matches)
            candidates = []
            if host:
                candidates = pool[fingerprints[host],sales]
            elif key != coalition_key(state["components"]):
                # Before an active replay exists, find independently audited subsets.
                # A summary grid binds prepared inputs. A partial run binds every dated return.
                for candidate in full_policies[policies[rid],sales]:
                    if r["file"] == "grid_results.csv":
                        proof = (candidate, scalar_keys[rid])
                        if proof not in grid_proofs:
                            try:
                                config_reader.verify_prepared(root/r["source"],r,configs[candidate])
                                grid_proofs[proof] = True
                            except EVIDENCE_ERRORS:
                                grid_proofs[proof] = False
                        matches = grid_proofs[proof]
                    else:
                        matches = rid in market_keys and market_keys[rid] == market_keys[candidate]
                    if matches:
                        candidates.append(candidate)
            if candidates:
                state["available"][key] = sorted(candidates, key=lambda i: (i != host,
                    by_id[i]["experiment"] != r["experiment"], by_id[i]["source"], by_id[i]["row"], i))
        if not host and len({fingerprints[i] for ids in state["available"].values() for i in ids}) > 1:
            state["warnings"].append("Pełne warianty różnią się audytem wejść. Do rozstrzygnięcia potrzebny jest audyt wariantu aktywnego.")
            state["available"].clear()
        if host:
            rejected = []
            expected = [mask_fractions(fractions,group) for group in masks.values()]
            for other in comparable[r["period"],signature(r["allocation"]),r["scenario"]]:
                if fingerprints[other] != fingerprints[host] and states[other]["fractions"] in expected:
                    fields = [k for k,v in checksums[host].items() if checksums[other][k] != v]
                    rejected.append(dict(id=other,fields=fields))
            state["rejected"] = rejected
        state["missing"] = [key for key in masks if key not in state["available"]]
        state["generate"] = bool(state["missing"])
        if r["detail"] == "summary" and r["file"] == "summary.csv" and "weekly_portfolio.csv" not in r["evidence"]:
            state["generate"] = False
            state["warnings"].append("Brak kalendarza tygodniowego lub zweryfikowanego wejścia siatki.")
        if r["file"] == "grid_results.csv":
            manifest = config_reader.document(grid_manifest(root/r["source"]))
            if "required_assets_union" in manifest and set(manifest["required_assets_union"]) != set(fractions):
                state["generate"] = False
                state["warnings"].append("Optymalizator użył wspólnych danych także dla aktywów bez alokacji. Samodzielny run ma inny zestaw wejściowy.")
        if not host:
            state["status"] = "summary" if r["detail"] == "summary" else "partial"
            state["warnings"].append("Brak pełnego audytu tygodniowego tego wariantu. Do analizy potrzebna jest również pełna symulacja bazowa.")
        elif not state["missing"]:
            spec = definition(by_id[host], fractions)
            spec["variants"] = {k:reference(by_id[ids[0]]) for k,ids in state["available"].items()}
            try:
                if host not in analyses:
                    analyses[host] = analyze_set(root,spec,by_id,evidence)
                state.update(status="complete", host=host)
            except EVIDENCE_ERRORS as exc:
                state.update(status="invalid", warnings=[str(exc)])
    diagnostics = apply_definitions(root,by_id,evidence,states,analyses)
    for state in states.values():
        if state.get("host") and state["host"] not in analyses:
            state.update(status="invalid", generate=False)
            state.pop("host")
    return states, analyses, configs, diagnostics


def apply_definitions(root, by_id, evidence, states, analyses):
    """Explicit source IDs and revision restrictions take precedence for the named host."""
    diagnostics = []
    used_names = set()
    for path in sorted(root.rglob("attribution_set.json")):
        host = None
        try:
            spec = json.loads(path.read_text())
            host = spec["variants"][coalition_key(spec["components"])]["id"]
            require(host in by_id and re.fullmatch("[a-z0-9_-]+", spec["id"]) and spec["id"] not in used_names
                    and spec["id"] not in by_id, "Invalid or duplicate explicit definition")
            require(spec["weights"] == by_id[host]["allocation"] and spec["rebalance"] == by_id[host]["rebalance"]
                    and all(spec["engine"].get(k) == v for k,v in REVIEWED_ENGINE.items()), "Explicit settings mismatch")
            require(all(ref["id"] in evidence for ref in spec["variants"].values()), "Missing verified source evidence")
            analysis = analyze_set(root,spec,by_id,evidence)
            analysis[0]["definition"] = str(path.relative_to(root))
            analyses[host] = analysis
            used_names.add(spec["id"])
            state = states[host]
            for k,ref in spec["variants"].items():
                ids = state["available"].get(k,[])
                state["available"][k] = [ref["id"],*[i for i in ids if i != ref["id"]]]
            state.update(status="complete", host=host, missing=[], generate=False)
        except EVIDENCE_ERRORS as exc:
            message = f"{path.relative_to(root)}: {exc}"
            diagnostics.append(message)
            if host in states:
                analyses.pop(host,None)
                states[host].update(status="invalid", warnings=[message], generate=False)
    return diagnostics
