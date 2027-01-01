#!/usr/bin/env python3
"""Open LiGaIr and SbTe2 after the calibration panel is CONSISTENT, and judge both (docs/calibration-panel.md).

    python3 scripts/calibration_open.py <panel folder> <folder with the candidate runs> [--final]

It gives no number or verdict for a candidate unless the panel passes and both runs can be read. Only these two are read.
WHAT IT PRINTS IS A CANDIDATE RESULT: it stays private (AGENTS.md), in chat or under data/raw/hazel/.
Standard library only.
"""
from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

import calibration_read as panel
from phonon_chain_report import allen_dynes

COVERED = {"ligair": "LiGaIr", "sbte2": "SbTe2"}
T_95 = {7: 1.943, 8: 1.895}          # Student's 95th percentile for n - 1 degrees of freedom
LAMBDA_RANGE = (0.60, 1.13)          # the panel's published range
TC_RULE_K, MU_STAR = 2.0, 0.13


def correction(ratios: list[float]) -> tuple[float, float]:
    """The average ratio, and the factor of the 90% range."""
    n, logs = len(ratios), [math.log(ratio) for ratio in ratios]
    return math.exp(statistics.mean(logs)), math.exp(T_95[n] * statistics.stdev(logs) * math.sqrt(1 + 1 / n))


def judge(run: dict, lam: tuple[float, float], omega: tuple[float, float]) -> tuple[str, dict]:
    """The verdict for one candidate, and the numbers behind it. ``lam`` and ``omega`` come from correction()."""
    if run["state"] == "unstable":
        return "FAILS: a mode below -5 cm-1", {}
    fixed_lambda, fixed_omega = run["lambda"] / lam[0], run["omega_log_k"] / omega[0]
    out = {"lambda": fixed_lambda, "omega_log_k": fixed_omega, "tc_k": allen_dynes(fixed_lambda, fixed_omega, MU_STAR),
           "tc_low_k": allen_dynes(fixed_lambda / lam[1], fixed_omega / omega[1], MU_STAR),
           "tc_high_k": allen_dynes(fixed_lambda * lam[1], fixed_omega * omega[1], MU_STAR)}
    if run["tc_k"] < TC_RULE_K:
        return "FAILS: Tc below 2 K by its own values", out
    if not LAMBDA_RANGE[0] <= fixed_lambda <= LAMBDA_RANGE[1]:
        return "NOT COVERED: the corrected lambda is outside 0.60 to 1.13", out
    if out["tc_k"] < TC_RULE_K:
        return "FAILS: Tc below 2 K by the corrected values", out
    if out["tc_low_k"] < TC_RULE_K:
        return "NEAR THE LINE: not a pass", out
    return "PASSES", out


def main(argv: list[str]) -> int:
    folders = [a for a in argv if a != "--final"]
    if len(folders) != 2 or not all(Path(f).is_dir() for f in folders):
        print("usage: calibration_open.py <panel folder> <folder with the candidate runs> [--final]", file=sys.stderr)
        return 2
    code = panel.main([folders[0], *(["--final"] if "--final" in argv else [])])
    if code:
        print("The candidates stay closed.")
        return code
    runs = {name: panel.one(Path(folders[1]) / name) for name in COVERED}
    waiting = {name: run.get("why", run["state"]) for name, run in runs.items() if run["state"] in ("missing", "not usable")}
    if waiting:
        print(f"The candidates stay closed: they are opened together, and {waiting} cannot be read.")
        return 3
    theirs = panel.published()
    ours = {name: run for name in theirs if (run := panel.one(Path(folders[0]) / name))["state"] == "ok"}
    lam, omega = (correction([ours[name][key] / theirs[name][key] for name in ours]) for key in ("lambda", "omega_log_k"))
    print("\nPRIVATE: candidate results. Do not commit, post or share them.")
    for name, run in runs.items():
        text, got = judge(run, lam, omega)
        print(f"{COVERED[name]}: {text}{' (provisional: spin-orbit coupling is left out)' if name == 'sbte2' else ''}")
        print(f"  lowest mode {run['lowest']:.1f} cm-1")
        if got:
            print(f"  its own values: lambda {run['lambda']:.3f}, wlog {run['omega_log_k']:.0f} K, Tc {run['tc_k']:.1f} K")
            print(f"  corrected: lambda {got['lambda']:.3f} (x/ {lam[1]:.2f}), wlog {got['omega_log_k']:.0f} K (x/ {omega[1]:.2f}),"
                  f" Tc {got['tc_k']:.1f} K (range {got['tc_low_k']:.1f} to {got['tc_high_k']:.1f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
