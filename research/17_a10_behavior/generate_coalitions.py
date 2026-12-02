#!/usr/bin/env python3
"""Write missing coalition YAML and a provenance manifest, without running a backtest."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shlex
import tempfile

import yaml

from attribution import coalitions, require
from coalition_catalog import build_catalog, reference
from coalition_evidence import ConfigEvidence, EVIDENCE_ERRORS, ResolvedConfig
from research_inventory import discover

HERE = Path(__file__).resolve().parent


def generate(root, record, state, config):
    require(state.get("generate") and state["missing"], "Brak zweryfikowanej konfiguracji lub brakujących wariantów.")
    directory = root / record["source"]
    ConfigEvidence().verify_prepared(directory,record,config)
    base = root/"17b1_2_coalitions"
    destination = base/"configs"/record["id"]/("request-" + "-".join(state["missing"]))
    runs = base/"runs"
    masks = coalitions(state["components"])
    files, variants = {}, {}
    for key in state["missing"]:
        name = f"coalition_{record['id']}_{key}"
        require(not any(p.is_dir() for p in runs.glob("*_"+name)), "Istnieje już katalog symulacji: "+name)
        cfg = deepcopy(config)
        for a in state["components"]:
            cfg["signals"][a]["sell_fraction"] = state["fractions"][a] if a in masks[key] else 0
        cfg["report"].update(run_name=name, output_dir=str(runs.resolve()))
        resolved = ResolvedConfig("run",cfg)
        require(all(resolved.signal_params(a).sell_fraction == (v if a in masks[key] else 0)
                    for a,v in state["fractions"].items()), "Błędna interwencja.")
        filename = key+".yaml"
        files[filename] = yaml.safe_dump(cfg,allow_unicode=True,sort_keys=True)
        variants[key] = dict(config=filename, sha256=sha256(files[filename].encode()).hexdigest(),
                             command=shlex.join(["python","work/backtest.py","run","--config",str(destination/filename)]))
    proof = {f:sha256((directory/f).read_bytes()).hexdigest() for f in
             (record["file"],"config_resolved.yaml","data_manifest.json","scan_manifest.json","optimizer_manifest.json") if (directory/f).is_file()}
    manifest = dict(schema_version=1, source=reference(record), source_file=record["file"], row=record["row"],
                    source_hashes=proof, components=state["components"], required=state["required"],
                    available=state["available"], requested=variants)
    files["manifest.json"] = json.dumps(manifest,ensure_ascii=False,indent=2)+"\n"
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        require(all((destination/k).is_file() and (destination/k).read_text() == v for k,v in files.items()),
                "Istniejący zestaw konfiguracji różni się od żądania.")
    else:
        with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
            staging = Path(temp)/"request"
            staging.mkdir()
            for filename,content in files.items():
                (staging/filename).write_text(content)
            staging.rename(destination)
    return destination, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research-dir",type=Path,default=HERE.parent)
    parser.add_argument("--record",required=True,help="Stable inventory record ID")
    args = parser.parse_args()
    root = args.research_dir.resolve()
    records = discover(root)
    states, _, configs, _ = build_catalog(root,records)
    try:
        by_id = {r["id"]:r for r in records}
        require(args.record in states,"Nieznany identyfikator.")
        state = states[args.record]
        require(state["generate"]," ".join(state["warnings"]) or "Brak konfiguracji do wygenerowania.")
        path, manifest = generate(root,by_id[args.record],state,configs[args.record])
    except EVIDENCE_ERRORS as exc:
        parser.exit(2,str(exc)+"\n")
    print(path/"manifest.json")
    for v in manifest["requested"].values():
        print(v["command"])
    print("python research/17_a10_behavior/build_explorer.py")


if __name__ == "__main__":
    main()
