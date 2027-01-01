#!/usr/bin/env python3
"""Packages for the eight-compound calibration panel (``docs/calibration-panel.md``).

Every compound has a published electron-phonon calculation (Bercx et al. 2025, ``docs/bercx-published-check.md``). They
are run with the same method as the nine candidates of the sweep of 2026-12-27, to measure how far that method's lambda
lies from the published one. The inputs are built by ``prepare_phonon_candidate.py``; only the folder, the starting
structures and the three phonon settings of the sweep (``tr2_ph``, ``alpha_mix``, ``nmix_ph``) differ.

    python scripts/prepare_calibration.py relax-input ysn3 <dir>     # a vc-relax input from the Materials Project cell
    python scripts/prepare_calibration.py package ysn3 <relax.out>   # the package, from the relaxed cell
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prepare_phonon_candidate as P  # noqa: E402

HOME = P.ROOT / "data/benchmarks/calibration"
START = HOME / "start-structures.json"         # Materials Project summary endpoint, fetched 2027-01-01
CUBIC = {"k": (12, 12, 12), "q": (4, 4, 4), "smoke_k": (6, 6, 6), "smoke_q": (2, 2, 2), "matdyn_k": (24, 24, 24)}
FLAT = {"k": (12, 12, 8), "q": (4, 4, 2), "smoke_k": (6, 6, 4), "smoke_q": (2, 2, 2), "matdyn_k": (24, 24, 16)}
# The published lambda, omega_log (meV) and Allen-Dynes Tc at mu* = 0.13 are in docs/bercx-made-metals-join.csv.
PANEL = {name: {"mp_id": mp_id, "formula": formula, "ph_time": "96:00:00", **mesh} for name, mp_id, formula, mesh in (
    ("ysn3", "mp-aaaaardb", "YSn3", CUBIC), ("liga2rh", "mp-aaaaahgz", "LiGa2Rh", CUBIC),
    ("liga2ir", "mp-aaaaaial", "LiGa2Ir", CUBIC), ("ligepd2", "mp-aaaabrvt", "LiGePd2", CUBIC),
    ("zrsbru", "mp-aaaabunx", "ZrSbRu", CUBIC), ("zrs", "mp-aaaaalqh", "ZrS", FLAT),
    ("tialpt", "mp-aaabgmgn", "TiAlPt", FLAT), ("ti2ga", "mp-aaaabtjr", "Ti2Ga", FLAT))}
SWEEP_PH = "    tr2_ph   = 1.0d-18\n    alpha_mix(1) = 0.3\n    nmix_ph  = 8"


def start_structure(mp_id: str) -> dict:
    entry = json.loads(START.read_text(encoding="utf-8"))[mp_id]
    return {"lattice": {"matrix": entry["cell_angstrom"]},
            "sites": [{"species": [{"element": element}], "abc": abc} for element, abc in entry["sites"]]}


def main() -> int:
    P.CANDIDATES, P.OUT, P.PP_SOURCE, P.load_structure = PANEL, HOME, HOME / "pp", start_structure
    status = P.main()
    if sys.argv[1] == "package":
        path = HOME / sys.argv[2] / "run" / "ph.in"
        text = path.read_text(encoding="utf-8")
        assert text.count("    tr2_ph   = 1.0d-14") == 1
        path.write_text(text.replace("    tr2_ph   = 1.0d-14", SWEEP_PH), encoding="utf-8")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
