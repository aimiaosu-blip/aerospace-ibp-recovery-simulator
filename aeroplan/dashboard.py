"""Build an offline, animated decision dashboard from validated simulator exports."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path


def rows(path):
    def value(s):
        if s == "":
            return None
        try:
            return int(s)
        except ValueError:
            try:
                return float(s)
            except ValueError:
                return s
    with path.open(newline="", encoding="utf-8") as fh:
        return [{k: value(v) for k, v in row.items()} for row in csv.DictReader(fh)]


def load_dashboard(output):
    out = Path(output)
    csv_dir = out / "csv"
    load = lambda n: rows(csv_dir / (n + ".csv"))
    manifest = json.loads((out / "manifest.json").read_text())
    root = json.loads((out / "root_causes.json").read_text())
    names = {r["scenario"]: r["scenario_name"] for r in load("dim_scenario")}
    metrics = {r["scenario"]: r for r in load("scenario_metrics")}
    evaluation = {r["scenario"]: r for r in load("scenario_evaluation")}
    weekly = defaultdict(dict)
    for w in load("weekly_kpi"):
        weekly[w["scenario"]][w["week"]] = dict(w, materials=[], families=[], sources=[], arrivals=[])
    for n, key in (("material_balance", "materials"), ("production_plan", "families")):
        for r in load(n):
            weekly[r["scenario"]][r["week"]][key].append(r)
    for r in load("supplier_release_load"):
        if r["release_week"] in weekly[r["scenario"]]:
            weekly[r["scenario"]][r["release_week"]]["sources"].append(r)
    arrivals = defaultdict(int)
    for r in load("supply_shipments"):
        arrivals[(r["scenario"], r["arrival_week"], r["supplier"], r["component"], r["mode"])] += r["units"]
    for (sid, week, supplier, component, mode), units in sorted(arrivals.items()):
        if week in weekly[sid]:
            weekly[sid][week]["arrivals"].append(dict(supplier=supplier, component=component, mode=mode, units=units))
    config = manifest["config"]
    # Validate the important dashboard aggregations against the original full-horizon facts.
    for sid, ws in weekly.items():
        assert sorted(ws) == list(range(1, config["weeks"] + 1)), (sid, "weekly coverage")
        m = metrics[sid]
        assert sum(r["produced"] for r in ws.values()) == m["produced"], (sid, "output")
        assert ws[config["weeks"]]["backlog"] == m["ending_backlog"], (sid, "ending backlog")
        assert sum(r["backlog"] for r in ws.values()) == m["backlog_unit_weeks"], (sid, "exposure")
        due = sum(r["demand_units"] for r in ws.values())
        assert due == m["demand_units"]
        if due:
            assert math.isclose(sum(r["on_time_due"] for r in ws.values()) / due, m["otif"], abs_tol=1e-9)
        for r in ws.values():
            assert r["used_hours"] <= r["available_hours"] + 1e-9
            for mat in r["materials"]:
                assert mat["opening_units"] + mat["receipts"] - mat["consumed"] == mat["closing_units"]
                assert sum(a["units"] for a in r["arrivals"] if a["component"] == mat["component"]) == mat["receipts"]
    return {
        "config": config,
        "source_hashes": {k: v for k, v in manifest["sha256"].items() if k.startswith("csv/")},
        "scenarios": [
            dict(id=sid, name=names[sid], metrics=metrics[sid],
                 evaluation=evaluation.get(sid), weeks=list(sorted(weekly[sid].values(), key=lambda r: r["week"])))
            for sid in sorted(names)
        ],
        "root": {k: root[k] for k in ("first_material_block_week", "first_receipt_deficit_week", "bottleneck_component", "constrained_suppliers", "receipt_deficits", "most_affected_family")},
        "sensitivity": json.loads((out / "sensitivity.json").read_text()),
    }


def build_dashboard(output):
    out = Path(output)
    data = load_dashboard(out)
    # JSON is embedded, so file:// works offline. Escape HTML-significant characters.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = Path(__file__).with_name("dashboard_template.html").read_text(encoding="utf-8")
    assert template.count("__AEROPLAN_DATA__") == 1
    path = out / "control_tower.html"
    path.write_text(template.replace("__AEROPLAN_DATA__", payload), encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts"), help="Existing simulator output directory")
    print(build_dashboard(parser.parse_args().output))
