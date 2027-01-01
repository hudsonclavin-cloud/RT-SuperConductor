#!/usr/bin/env python3
"""Read the eight-compound calibration panel and apply the rule of ``docs/calibration-panel.md``.

    python3 scripts/calibration_read.py <folder with one run per compound> [--final]

Standard library only, so it runs on a login node. While a run is missing or unfinished it shows which, and no number,
so that nobody decides to stop waiting after seeing the other ratios. With --final such a run counts as giving no value.
Read the line that begins RESULT:, not the exit status alone. The compounds are not candidates, but their results are
this project's own, so the output stays private until the owner says otherwise.
"""
from __future__ import annotations

import csv
import json
import math
import statistics
import sys
from pathlib import Path

from phonon_chain_report import report as chain_report

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "docs/bercx-made-metals-join.csv"
PANEL = {"ysn3": "YSn3", "liga2rh": "LiGa2Rh", "liga2ir": "LiGa2Ir", "ligepd2": "LiGePd2", "zrsbru": "ZrSbRu",
         "zrs": "ZrS", "tialpt": "TiAlPt", "ti2ga": "Ti2Ga"}
K_PER_MEV = 11.604518
IMAGINARY_BELOW_CM1 = -5.0
MAX_SD, MAX_OFF, MIN_VALUES = 0.15, 0.30, 7     # of ln(ours / published); see the document


def published() -> dict[str, dict]:
    with open(PUBLISHED, newline="", encoding="utf-8") as handle:
        rows = {row["formula"]: row for row in csv.DictReader(handle) if row["bercx_lambda"]}
    return {name: {"lambda": float(rows[formula]["bercx_lambda"]),
                   "omega_log_k": float(rows[formula]["bercx_omega_log_mev"]) * K_PER_MEV,
                   "tc_k": float(rows[formula]["bercx_tc_allen_dynes_k"])} for name, formula in PANEL.items()}


def one(run: Path) -> dict:
    """What a run gives: ``state`` is ok, unstable, missing or not usable (with the reason).

    A phonon step that ends early leaves no report.json, so the report is then made here from the q-points it finished.
    """
    try:
        file = run / "run" / "report.json"
        report = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else chain_report(run / "run")
        wanted = int((run / "run" / f"{run.name}.dyn0").read_text(encoding="utf-8").split()[3])
    except (OSError, ValueError, IndexError, StopIteration):
        return {"state": "missing"}
    try:
        return judge(run.name, report, wanted)
    except (AttributeError, KeyError, TypeError) as error:
        return {"state": "not usable", "why": f"its report could not be read ({error!r})"}


def judge(name: str, report: dict, wanted: int) -> dict:
    lowest, head = report.get("lowest_frequency_cm1"), report.get("headline") or {}
    unstable = lowest is not None and lowest < IMAGINARY_BELOW_CM1
    for bad, why in ((report.get("name") != name, "it is another compound's report"),
                     (report.get("mode") != "full", "not a full run"),
                     (unstable, ""),                 # counts whatever else is missing: a bad mode can spoil lambda itself
                     (report.get("q_point_files") != wanted, "q-points are missing"),
                     (not report["quantum_espresso"]["all_finished"], "a step did not finish"),
                     (report["coupling_fit_mesh"]["matches"] is not True, "the coupling mesh is not confirmed"),
                     (lowest is None or not min(head.get("lambda") or 0, head.get("omega_log_k") or 0) > 0, "no lambda"),
                     (abs(head.get("broadening_ry", 0) - 0.020) > 1e-9, "no value at 0.020 Ry")):
        if bad:
            return {"state": "not usable", "why": why} if why else {"state": "unstable", "lowest": lowest}
    return {"state": "ok", "lowest": lowest, "lambda": head["lambda"], "omega_log_k": head["omega_log_k"],
            "tc_k": head["tc_allen_dynes_k_mu_0.13"]}


def spread(ratios: list[float]) -> dict:
    """The average factor, the sample standard deviation of ln(ratio), and the furthest ln(ratio) from the average."""
    logs = [math.log(ratio) for ratio in ratios]
    mean = statistics.mean(logs)
    return {"factor": math.exp(mean), "sd": statistics.stdev(logs), "furthest": max(abs(x - mean) for x in logs)}


def main(argv: list[str]) -> int:
    final = "--final" in argv
    folders = [a for a in argv if a != "--final"]
    if len(folders) != 1 or folders[0].startswith("-") or not Path(folders[0]).is_dir():
        print("usage: calibration_read.py <folder with one run per compound> [--final]", file=sys.stderr)
        return 2
    theirs = published()
    ours = {name: one(Path(folders[0]) / name) for name in theirs}
    waiting = [name for name, got in ours.items() if got["state"] in ("missing", "not usable")]
    for name in waiting:
        print(f"{name:8}  {ours[name]['state']}{': ' + ours[name]['why'] if 'why' in ours[name] else ''}")
    if waiting and not final:
        print(f"RESULT: not yet ({len(waiting)} of {len(theirs)} without a usable report; no numbers are shown until all are in)")
        return 3
    print("compound  lowest   lambda ours/published = ratio   wlog ours/published = ratio   Tc(0.13) ours/published")
    lambdas, omegas, unstable = [], [], []
    for name, ref in theirs.items():
        got = ours[name]
        if name in waiting:
            continue
        if got["state"] == "unstable":
            unstable.append(name)
            print(f"{name:8}  {got['lowest']:6.1f}   UNSTABLE")
            continue
        pair = got["lambda"] / ref["lambda"], got["omega_log_k"] / ref["omega_log_k"]
        print(f"{name:8}  {got['lowest']:6.1f}   {got['lambda']:.3f} / {ref['lambda']:.3f} = {pair[0]:.2f}"
              f"   {got['omega_log_k']:.0f} / {ref['omega_log_k']:.0f} = {pair[1]:.2f}   {got['tc_k']:.1f} / {ref['tc_k']:.1f}")
        lambdas.append(pair[0])
        omegas.append(pair[1])
    checks = {f"at least {MIN_VALUES} of {len(theirs)} compounds give a value ({len(lambdas)})": len(lambdas) >= MIN_VALUES,
              f"no compound is unstable ({' '.join(unstable) or 'none'})": not unstable}
    for label, ratios in (("lambda", lambdas), ("wlog", omegas)):
        if len(ratios) >= 2:
            got = spread(ratios)
            print(f"{label}: ours is {got['factor']:.3f} times theirs on average")
            checks[f"{label}: spread {got['sd']:.3f}, limit {MAX_SD}"] = got["sd"] <= MAX_SD
            if label == "lambda":
                checks[f"{label}: furthest from the average {got['furthest']:.3f}, limit {MAX_OFF:.2f}"] = got["furthest"] <= MAX_OFF
    for text, met in checks.items():
        print(f"  {'yes' if met else 'NO '}  {text}")
    consistent = all(checks.values())
    print("RESULT: " + ("CONSISTENT" if consistent else "NOT CONSISTENT"))
    return 0 if consistent else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
