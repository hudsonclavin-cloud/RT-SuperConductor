#!/usr/bin/env python3
"""Cheap checks before two compounds get a Hazel package (plan: docs/eph-candidate-reading.md, "Gate checks").

    python scripts/gate_checks.py build      # inputs and pseudopotentials into data/raw/gate-checks/ (git-ignored)
    bash data/raw/gate-checks/queue.sh       # runs steps in order within a 110-minute window; rerun to continue
    python scripts/gate_checks.py summarize [out.json]  # default docs/gate-checks.json; never replaces a different file

La3Cr2N6 (mp-aaabgkoj): is the non-magnetic state the ground state? Total energies, plain PBE, of four orders:
non-magnetic, ferromagnetic, the two Cr layers of a bilayer opposite (primitive cell), and an in-plane checkerboard with
the layers opposite (a sqrt2 x sqrt2 cell). Li2Ta3N5 (mp-aaaabqfb): is it a metal? Density of states at the Fermi level.
Both use the Materials Project structures unrelaxed, the Hazel chain's ONCV PBE pseudopotentials and 90 Ry, and a smaller
smearing (Marzari-Vanderbilt 0.01 Ry) for energy differences. La has no ONCV potential in that set, so it uses a PAW
potential generated here with ld1.x from the pslibrary 1.0.0 recipe (La.pbe-spfn-kjpaw_psl.1.0.0).
"""
from __future__ import annotations

import gzip
import json
import math
import re
import shutil
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "data/raw/gate-checks"
STRUCTURES = ROOT / "data/raw/mp-structures/structures.jsonl.gz"
PP_LOCAL = ROOT / "data/benchmarks/candidates/pp"
ONCV = "https://raw.githubusercontent.com/pipidog/ONCVPSP/master/abinit/{}_ONCV_PBE_sr.upf"
LA_PAW = "La.pbe-spfn-kjpaw_psl.1.0.0.UPF"
QE = "/tmp/claude-0/-home-user-RT-SuperConductor/0f4c66c3-a77a-531f-aa70-6b31662ad746/scratchpad/appspace/envs/rtsc-qe/bin"
RELAX = "/tmp/claude-0/-home-user-RT-SuperConductor/0f4c66c3-a77a-531f-aa70-6b31662ad746/scratchpad/rt-relax"
OUT = ROOT / "docs/gate-checks.json"
RY_EV = 13.605693123
START_MOMENT = 0.6                                   # starting_magnetization for Cr (fraction of its valence charge)


def mp_structure(mp_id: str):
    from pymatgen.core import Structure
    with gzip.open(STRUCTURES, "rt", encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row["mp_id"] == mp_id:
                return Structure.from_dict(row["structure"])
    raise SystemExit(f"{mp_id} not in {STRUCTURES}")


def kmesh(structure, spacing: float) -> list[int]:
    """Points per reciprocal vector for a spacing in 1/angstrom (2 pi included)."""
    return [max(1, math.ceil(np.linalg.norm(b) / spacing)) for b in structure.lattice.reciprocal_lattice.matrix]


def pseudo(element: str) -> str:
    return LA_PAW if element == "La" else f"{element}_ONCV_PBE_sr.upf"


def pw_text(prefix, calculation, structure, species_of, magnet, k, extra_system=(), nbnd=None):
    """species_of(site) gives the species label; magnet maps label -> starting_magnetization (None: nspin 1)."""
    from pymatgen.core import Element
    labels = sorted({species_of(s) for s in structure}, key=lambda x: (re.sub(r"\d", "", x), x))
    element = {lab: re.sub(r"\d", "", lab) for lab in labels}
    system = ["    ibrav = 0", f"    nat = {len(structure)}", f"    ntyp = {len(labels)}", "    ecutwfc = 90",
              "    occupations = 'smearing'" if "tetrahedra" not in " ".join(extra_system) else "",
              "    smearing = 'mv'" if "tetrahedra" not in " ".join(extra_system) else "",
              "    degauss = 0.01" if "tetrahedra" not in " ".join(extra_system) else "", *extra_system]
    if nbnd:
        system.append(f"    nbnd = {nbnd}")
    if magnet is not None:
        system.append("    nspin = 2")
        system += [f"    starting_magnetization({i + 1}) = {magnet.get(lab, 0.0)}" for i, lab in enumerate(labels)]
    lines = [" &control", f"    calculation = '{calculation}'", f"    prefix = '{prefix}'", "    pseudo_dir = './pp'",
             "    outdir = './tmp'", " /", " &system", *[s for s in system if s], " /",
             " &electrons", "    mixing_beta = 0.2", "    conv_thr = 1.0d-9", "    electron_maxstep = 300", " /",
             "ATOMIC_SPECIES"]
    lines += [f" {lab} {float(Element(element[lab]).atomic_mass):.4f} {pseudo(element[lab])}" for lab in labels]
    lines.append("CELL_PARAMETERS angstrom")
    lines += [" " + " ".join(f"{x:.9f}" for x in row) for row in structure.lattice.matrix]
    lines.append("ATOMIC_POSITIONS crystal")
    lines += [f" {species_of(s)} " + " ".join(f"{x:.9f}" for x in s.frac_coords) for s in structure]
    lines += ["K_POINTS automatic", " " + " ".join(str(x) for x in k) + " 0 0 0", ""]
    return "\n".join(lines)


def checkerboard_cell(primitive):
    """A sqrt2 x sqrt2 cell of La3Cr2N6 with Cr signs alternating in plane and between the two layers of a bilayer."""
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer
    conv = SpacegroupAnalyzer(primitive, symprec=1e-2).get_conventional_standard_structure()
    big = conv.copy()
    big.make_supercell([[1, 1, 0], [-1, 1, 0], [0, 0, 1]])
    inv = np.linalg.inv(conv.lattice.matrix)
    mags = []
    for site in big:
        if site.specie.symbol != "Cr":
            mags.append(0.0)
            continue
        fx, fy, fz = site.coords @ inv
        i, j = math.floor(fx + 1e-4), math.floor(fy + 1e-4)
        centre = min((0.0, 0.5, 1.0), key=lambda c: abs(fz % 1.0 - c))
        layer = 1 if (fz % 1.0) - centre > 0 else -1
        mags.append(float((-1) ** (i + j) * layer))
    big.add_site_property("magmom", mags)
    prim = big.get_primitive_structure(use_site_props=True)
    up = sum(1 for m in prim.site_properties["magmom"] if m > 0)
    down = sum(1 for m in prim.site_properties["magmom"] if m < 0)
    if up != down or up == 0:
        raise SystemExit(f"checkerboard cell is not compensated: {up} up, {down} down")
    return prim


def cmd_build() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    pp = WORK / "pp"
    pp.mkdir(exist_ok=True)
    for element in ("Li", "Ta"):
        src = next(iter(Path("/tmp").rglob(f"{element}_ONCV_PBE_sr.upf")), None) if not (PP_LOCAL / f"{element}_ONCV_PBE_sr.upf").is_file() \
            else PP_LOCAL / f"{element}_ONCV_PBE_sr.upf"
        if not (pp / f"{element}_ONCV_PBE_sr.upf").is_file():
            if src is None:
                urllib.request.urlretrieve(ONCV.format(element), pp / f"{element}_ONCV_PBE_sr.upf")
            else:
                shutil.copy(src, pp / f"{element}_ONCV_PBE_sr.upf")
    for element in ("Cr", "N"):
        if not (pp / f"{element}_ONCV_PBE_sr.upf").is_file():
            urllib.request.urlretrieve(ONCV.format(element), pp / f"{element}_ONCV_PBE_sr.upf")
    if not (pp / LA_PAW).is_file():
        raise SystemExit(f"generate {LA_PAW} with ld1.x (pslibrary paw_ps_high.job, La spfn block) into {pp}")

    lacrn = mp_structure("mp-aaabgkoj")
    plain = lambda s: s.specie.symbol  # noqa: E731
    k = kmesh(lacrn, 0.20)
    d = WORK / "la3cr2n6"
    d.mkdir(exist_ok=True)
    (d / "nm.in").write_text(pw_text("nm", "scf", lacrn, plain, None, k))
    (d / "fm.in").write_text(pw_text("fm", "scf", lacrn, plain, {"Cr": START_MOMENT}, k))
    cr = [i for i, s in enumerate(lacrn) if s.specie.symbol == "Cr"]
    if len(cr) != 2:
        raise SystemExit(f"expected 2 Cr in the primitive cell, found {len(cr)}")
    zs = {i: lacrn[i].coords @ lacrn.lattice.matrix[2] for i in cr}
    upper = max(cr, key=lambda i: zs[i])
    layered = lambda s: ("Cr1" if s is lacrn[upper] else "Cr2") if s.specie.symbol == "Cr" else s.specie.symbol  # noqa: E731
    (d / "afm_bilayer.in").write_text(pw_text("afm_bilayer", "scf", lacrn, layered,
                                              {"Cr1": START_MOMENT, "Cr2": -START_MOMENT}, k))
    board = checkerboard_cell(lacrn)
    signed = lambda s: ("Cr1" if s.properties["magmom"] > 0 else "Cr2") if s.specie.symbol == "Cr" else s.specie.symbol  # noqa: E731
    (d / "afm_checker.in").write_text(pw_text("afm_checker", "scf", board, signed,
                                              {"Cr1": START_MOMENT, "Cr2": -START_MOMENT}, kmesh(board, 0.20)))

    litan = mp_structure("mp-aaaabqfb")
    d = WORK / "li2ta3n5"
    d.mkdir(exist_ok=True)
    (d / "scf.in").write_text(pw_text("lt", "scf", litan, plain, None, kmesh(litan, 0.22)))
    (d / "nscf.in").write_text(pw_text("lt", "nscf", litan, plain, None, kmesh(litan, 0.14),
                                       extra_system=("    occupations = 'tetrahedra_opt'",), nbnd=90))
    (d / "dos.in").write_text(" &dos\n    prefix = 'lt'\n    outdir = './tmp'\n    DeltaE = 0.01\n"
                              "    fildos = 'lt.dos'\n /\n")
    mpi = f"{QE}/mpirun --allow-run-as-root --oversubscribe -np 4 {QE}/pw.x -nk 4"
    steps = [(f"{WORK}/li2ta3n5", "scf"), (f"{WORK}/li2ta3n5", "nscf"), (f"{WORK}/li2ta3n5", "dos"),
             (f"{WORK}/la3cr2n6", "nm"),
             # After the first ferromagnetic result decided the La3Cr2N6 gate (2026-11-29), the relaxations go first.
             (f"{RELAX}/mg2rhh6", "relax"), (f"{RELAX}/srb3c3", "relax"),
             (f"{RELAX}/li2ta3n5", "relax"),  # the package relaxation after its gate passed (2026-11-29)
             (f"{WORK}/la3cr2n6", "fm"), (f"{WORK}/la3cr2n6", "afm_bilayer"), (f"{WORK}/la3cr2n6", "afm_checker")]
    # One call of this script uses at most WINDOW seconds (the session's background jobs are stopped at 2 h): each
    # pw.x run gets max_seconds for what is left, stops cleanly when it runs out, and resumes with restart_mode on the
    # next call. Finished steps ('JOB DONE' without 'Maximum CPU time exceeded') are skipped.
    script = ["#!/bin/bash", "export OMP_NUM_THREADS=1  # one thread per MPI rank: 4 ranks on 4 cores",
              "WINDOW=${WINDOW:-6600}; START=$(date +%s)",
              f"for d in {WORK}/la3cr2n6 {WORK}/li2ta3n5; do ln -sfn ../pp $d/pp; done",
              "log() { echo \"$(date -u +%FT%TZ) $*\" >> " + str(WORK) + "/queue.log; }",
              "run() {  # folder step executable",
              "  cd \"$1\" || return 1",
              "  if [ -f \"$2.out\" ] && grep -q 'JOB DONE' \"$2.out\" && ! grep -q 'Maximum CPU time exceeded' \"$2.out\"; then return 0; fi",
              "  left=$(( WINDOW - $(date +%s) + START - 300 ))",
              "  if [ $left -lt 900 ]; then log \"window used up before $1/$2\"; exit 3; fi",
              "  if [ \"$3\" = dos ]; then " + f"{QE}/dos.x" + " -in \"$2.in\" > \"$2.out\" 2>&1; log \"$1/$2 done\"; return 0; fi",
              "  restart=''",
              "  if [ -f \"$2.out\" ] && grep -q 'Maximum CPU time exceeded' \"$2.out\" && [ \"$2\" != nscf ]; then",
              "    restart=\"    restart_mode = 'restart'\"; mv \"$2.out\" \"$2.out.$(ls $2.out.* 2>/dev/null | wc -l)\"; fi",
              "  awk -v ms=\"    max_seconds = $left\" -v rs=\"$restart\" '/calculation *=/{print; print ms; if (rs!=\"\") print rs; next} /max_seconds|restart_mode/{next} {print}' \"$2.in\" > \"$2.run.in\"",
              "  log \"$1/$2 start (max_seconds $left${restart:+, restart})\"",
              f"  {mpi} -in \"$2.run.in\" > \"$2.out\" 2>\"$2.err\"",
              "  if grep -q 'Maximum CPU time exceeded' \"$2.out\"; then log \"$1/$2 paused at the window\"; exit 3; fi",
              "  if ! grep -q 'JOB DONE' \"$2.out\"; then log \"$1/$2 FAILED (no JOB DONE): queue stopped\"; exit 1; fi",
              "  rm -f ./tmp/*.wfc* ./tmp/*.mix* ./tmp/*.save/wfc*  # wavefunctions are not needed afterwards; the disk is small",
              "  log \"$1/$2 ended: JOB DONE\"",
              "}"]
    for folder, step in steps:
        script.append(f"run {folder} {step} {'dos' if step == 'dos' else 'pw'}")
    script.append("log 'all steps finished'")
    (WORK / "queue.sh").write_text("\n".join(script) + "\n")
    print(json.dumps({"la3cr2n6_sites": len(lacrn), "checker_sites": len(board), "la3cr2n6_k": k,
                      "li2ta3n5_sites": len(litan), "li2ta3n5_k_scf": kmesh(litan, 0.22),
                      "li2ta3n5_k_nscf": kmesh(litan, 0.14)}, indent=1))


def last(pattern: str, text: str):
    found = re.findall(pattern, text)
    return found[-1] if found else None


def num(text: str | None) -> float | None:
    return float(text) if text else None                         # None, not NaN: the JSON stays valid


def cmd_summarize(out_path: str | Path | None = None) -> dict:
    out: dict = {"plan": "docs/eph-candidate-reading.md (Gate checks)", "la3cr2n6": {}, "li2ta3n5": {}}
    d = WORK / "la3cr2n6"
    for step in ("nm", "fm", "afm_bilayer", "afm_checker"):
        f = d / f"{step}.out"
        if not f.is_file():
            continue
        t = f.read_text(errors="replace")
        energy = last(r"!\s+total energy\s+=\s+(-?\d+\.\d+) Ry", t)
        n_cr = len(set(re.findall(r"^\s+(\d+)\s+Cr\d?\s+tau\(", t, re.M))) or None  # pw.x's site list
        nat = int(last(r"number of atoms/cell\s+=\s+(\d+)", t) or 0)
        moments = [float(m) for m in re.findall(r"atom\s+\d+ \(R=[^)]*\)\s+charge=\s*[-\d.]+\s+magn=\s*(-?[\d.]+)", t)]
        out["la3cr2n6"][step] = {"done": "JOB DONE" in t, "atoms": nat,
                                 "energy_ry": float(energy) if energy else None,
                                 "total_magnetization": num(last(r"total magnetization\s+=\s+(-?[\d.]+)", t)),
                                 "absolute_magnetization": num(last(r"absolute magnetization\s+=\s+(-?[\d.]+)", t)),
                                 "largest_site_moment": max((abs(m) for m in moments[-nat:]), default=None) if nat else None}
        out["la3cr2n6"][step]["n_cr"] = n_cr
    nm = out["la3cr2n6"].get("nm", {})
    for step, r in out["la3cr2n6"].items():
        if step != "nm" and r.get("energy_ry") is not None and nm.get("energy_ry") is not None:
            per_cell = r["atoms"] / nm["atoms"]                      # cells of 11 atoms in this cell
            n_cr = r["n_cr"] or 2 * per_cell
            r["minus_nm_mev_per_cr"] = round((r["energy_ry"] - per_cell * nm["energy_ry"]) * RY_EV * 1000 / n_cr, 2)
            r["fails_gate"] = bool(r["minus_nm_mev_per_cr"] < -2 and (r["largest_site_moment"] or 0) >= 0.2)
    if any(r.get("fails_gate") for r in out["la3cr2n6"].values()):
        out["la3cr2n6_verdict"] = "fail: an order has a Cr moment of 0.2 muB or more, more than 2 meV/Cr below NM"
    d = WORK / "li2ta3n5"
    nscf = (d / "nscf.out").read_text(errors="replace") if (d / "nscf.out").is_file() else ""
    dosf = d / "lt.dos"
    if dosf.is_file() and nscf:
        ef = float(last(r"the Fermi energy is\s+(-?[\d.]+) ev", nscf))
        e, g = np.loadtxt(dosf, usecols=(0, 1), unpack=True)
        near = np.abs(e - ef) <= 0.05
        formula_units = int(last(r"number of atoms/cell\s+=\s+(\d+)", nscf)) / 10
        out["li2ta3n5"] = {"fermi_ev": ef, "dos_at_ef_per_ev_per_fu": round(float(np.interp(ef, e, g)) / formula_units, 3),
                           "min_dos_within_50mev_per_fu": round(float(g[near].min()) / formula_units, 4),
                           "formula_units_in_cell": formula_units}
        r = out["li2ta3n5"]                                          # the pre-registered rule; "gap" = DOS below 0.01
        gap = r["min_dos_within_50mev_per_fu"] < 0.01
        r["verdict"] = ("fail" if gap or r["dos_at_ef_per_ev_per_fu"] < 0.2 else
                        "pass" if r["dos_at_ef_per_ev_per_fu"] >= 0.5 else "marginal: the owner decides")
    data = (json.dumps(out, indent=1) + "\n").encode("utf-8")
    target = Path(out_path) if out_path else OUT                     # a given path is relative to the current folder
    if target.is_file():
        if target.read_bytes() != data:
            # docs/ is append-only (AGENTS.md): an earlier summary stays as it was, and a new one gets a new name.
            sys.exit(f"refusing to replace {target}, which holds an earlier summary; "
                     f"pass a new path, e.g. docs/gate-checks-<date>.json")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(data.decode("utf-8"), end="")
    return out


if __name__ == "__main__":
    args = sys.argv[1:] or ["build"]
    if args == ["build"]:
        cmd_build()
    elif args[0] == "summarize" and len(args) <= 2 and all(args[1:]):
        cmd_summarize(args[1] if len(args) == 2 else None)
    else:
        sys.exit("usage: gate_checks.py [build | summarize [out.json]]")
