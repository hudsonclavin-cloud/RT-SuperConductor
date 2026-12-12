#!/usr/bin/env python3
"""Cheap checks before two compounds get a Hazel package (plan: docs/eph-candidate-reading.md, "Gate checks").

    python scripts/gate_checks.py build      # inputs and pseudopotentials into data/raw/gate-checks/ (git-ignored)
    bash data/raw/gate-checks/queue.sh       # runs steps in order within a 110-minute window; rerun to continue
    python scripts/gate_checks.py summarize [out.json]  # default docs/gate-checks.json; never replaces a different file
    python scripts/gate_checks.py build-lirun          # LiRuN inputs and data/raw/gate-checks/lirun-queue.sh (added 2026-12-01)
    bash data/raw/gate-checks/lirun-queue.sh           # as queue.sh; rerun to continue
    python scripts/gate_checks.py summarize-lirun [out.json]  # default docs/gate-checks-lirun.json; never replaces one

La3Cr2N6 (mp-aaabgkoj): is the non-magnetic state the ground state? Total energies, plain PBE, of four orders:
non-magnetic, ferromagnetic, the two Cr layers of a bilayer opposite (primitive cell), and an in-plane checkerboard with
the layers opposite (a sqrt2 x sqrt2 cell). Li2Ta3N5 (mp-aaaabqfb): is it a metal? Density of states at the Fermi level.
LiRuN (mp-aaacgoop, added 2026-12-01): the same question for Ru, with six orders (non-magnetic, ferromagnetic, three
antiparallel arrangements of the four Ru in the cell, and one alternating along the short a axis in a doubled cell).
All use the Materials Project structures unrelaxed, the Hazel chain's ONCV PBE pseudopotentials and 90 Ry, and a smaller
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
START_MOMENT = 0.6                                   # starting_magnetization for Cr and Ru (fraction of the whole
LOW_MOMENT = 0.15                                    # pseudo-valence: 0.6 x 16 is about 9.6 muB for Ru); LiRuN's second start
OUT_LIRUN = ROOT / "docs/gate-checks-lirun.json"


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


def queue_script(steps, folders, log_path) -> str:
    """A bash queue that runs pw.x (or dos.x) steps in order, within one 110-minute window per call."""
    mpi = f"{QE}/mpirun --allow-run-as-root --oversubscribe -np 4 {QE}/pw.x -nk 4"
    # One call of this script uses at most WINDOW seconds (the session's background jobs are stopped at 2 h): each
    # pw.x run gets max_seconds for what is left, stops cleanly when it runs out, and resumes with restart_mode on the
    # next call. Finished steps ('JOB DONE' without 'Maximum CPU time exceeded') are skipped.
    script = ["#!/bin/bash", "export OMP_NUM_THREADS=1  # one thread per MPI rank: 4 ranks on 4 cores",
              "WINDOW=${WINDOW:-6600}; START=$(date +%s)",
              f"for d in {' '.join(str(f) for f in folders)}; do ln -sfn ../pp $d/pp; done",
              "log() { echo \"$(date -u +%FT%TZ) $*\" >> " + str(log_path) + "; }",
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
              "  if grep -q 'convergence NOT achieved' \"$2.out\"; then log \"$1/$2 FAILED (not converged): queue stopped\"; exit 1; fi",
              "  rm -f ./tmp/*.wfc* ./tmp/*.mix* ./tmp/*.save/wfc*  # wavefunctions are not needed afterwards; the disk is small",
              "  log \"$1/$2 ended: JOB DONE\"",
              "}"]
    for folder, step in steps:
        script.append(f"run {folder} {step} {'dos' if step == 'dos' else 'pw'}")
    script.append("log 'all steps finished'")
    return "\n".join(script) + "\n"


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
    steps = [(f"{WORK}/li2ta3n5", "scf"), (f"{WORK}/li2ta3n5", "nscf"), (f"{WORK}/li2ta3n5", "dos"),
             (f"{WORK}/la3cr2n6", "nm"),
             # After the first ferromagnetic result decided the La3Cr2N6 gate (2026-11-29), the relaxations go first.
             (f"{RELAX}/mg2rhh6", "relax"), (f"{RELAX}/srb3c3", "relax"),
             (f"{RELAX}/li2ta3n5", "relax"),  # the package relaxation after its gate passed (2026-11-29)
             (f"{WORK}/la3cr2n6", "fm"), (f"{WORK}/la3cr2n6", "afm_bilayer"), (f"{WORK}/la3cr2n6", "afm_checker")]
    (WORK / "queue.sh").write_text(queue_script(steps, (f"{WORK}/la3cr2n6", f"{WORK}/li2ta3n5"), WORK / "queue.log"))
    print(json.dumps({"la3cr2n6_sites": len(lacrn), "checker_sites": len(board), "la3cr2n6_k": k,
                      "li2ta3n5_sites": len(litan), "li2ta3n5_k_scf": kmesh(litan, 0.22),
                      "li2ta3n5_k_nscf": kmesh(litan, 0.14)}, indent=1))


def last(pattern: str, text: str):
    found = re.findall(pattern, text)
    return found[-1] if found else None


def num(text: str | None) -> float | None:
    return float(text) if text else None                         # None, not NaN: the JSON stays valid


def orders_summary(folder: Path, steps, metal: str, metal_per_nm_cell: int, cell_moment: bool = False) -> dict:
    """Energy and moments of each order's pw.x output, and the gate rule: a moment of 0.2 muB or more on a site, more
    than 2 meV per metal atom below the non-magnetic state ("nm", which must be the first step). With cell_moment, the
    moment is the larger of the sphere moment and the absolute magnetization per metal atom (LiRuN's amended rule).
    An order is done only if it converged: JOB DONE, an energy, no pause at the window and no 'convergence NOT
    achieved' (pw.x prints JOB DONE in those cases too)."""
    key = metal.lower()
    orders: dict = {}
    for step in steps:
        f = folder / f"{step}.out"
        if not f.is_file():
            continue
        t = f.read_text(errors="replace")
        energy = last(r"!\s+total energy\s+=\s+(-?\d+\.\d+) Ry", t)
        n_metal = len(set(re.findall(rf"^\s+(\d+)\s+{metal}\d?\s+tau\(", t, re.M))) or None  # pw.x's site list
        nat = int(last(r"number of atoms/cell\s+=\s+(\d+)", t) or 0)
        moments = [float(m) for m in re.findall(r"atom\s+\d+ \(R=[^)]*\)\s+charge=\s*[-\d.]+\s+magn=\s*(-?[\d.]+)", t)]
        converged = ("JOB DONE" in t and energy is not None and "Maximum CPU time exceeded" not in t
                     and "convergence NOT achieved" not in t)
        orders[step] = {"done": converged, "atoms": nat,
                        "energy_ry": float(energy) if energy else None,
                        "total_magnetization": num(last(r"total magnetization\s+=\s+(-?[\d.]+)", t)),
                        "absolute_magnetization": num(last(r"absolute magnetization\s+=\s+(-?[\d.]+)", t)),
                        "largest_site_moment": max((abs(m) for m in moments[-nat:]), default=None) if nat else None}
        orders[step][f"n_{key}"] = n_metal
    nm = orders.get("nm", {})
    for step, r in orders.items():
        if step != "nm" and r.get("energy_ry") is not None and nm.get("energy_ry") is not None:
            per_cell = r["atoms"] / nm["atoms"]                      # non-magnetic cells in this cell
            n_metal = r[f"n_{key}"] or metal_per_nm_cell * per_cell
            r[f"minus_nm_mev_per_{key}"] = round((r["energy_ry"] - per_cell * nm["energy_ry"]) * RY_EV * 1000 / n_metal, 2)
            moment = r["largest_site_moment"] or 0
            if cell_moment:
                r[f"absolute_magnetization_per_{key}"] = round((r["absolute_magnetization"] or 0) / n_metal, 4)
                moment = max(moment, r[f"absolute_magnetization_per_{key}"])
            r["fails_gate"] = bool(r[f"minus_nm_mev_per_{key}"] < -2 and moment >= 0.2)
            if cell_moment:
                r["moment_for_rule"] = round(moment, 4)
    return orders


def write_summary(out: dict, target: Path) -> None:
    """Write the JSON unless the target already holds a different summary (docs/ is append-only, AGENTS.md)."""
    data = (json.dumps(out, indent=1) + "\n").encode("utf-8")
    if target.is_file():
        if target.read_bytes() != data:
            sys.exit(f"refusing to replace {target}, which holds an earlier summary; "
                     f"pass a new path, e.g. docs/gate-checks-<date>.json")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(data.decode("utf-8"), end="")


def cmd_summarize(out_path: str | Path | None = None) -> dict:
    out: dict = {"plan": "docs/eph-candidate-reading.md (Gate checks)", "la3cr2n6": {}, "li2ta3n5": {}}
    out["la3cr2n6"] = orders_summary(WORK / "la3cr2n6", ("nm", "fm", "afm_bilayer", "afm_checker"), "Cr", 2)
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
    write_summary(out, Path(out_path) if out_path else OUT)          # a given path is relative to the current folder
    return out


LIRUN_ORDERS = ("nm", "fm", "afm_a", "afm_b", "afm_c", "afm_chain")
LIRUN_LOW = ("fm_low", "afm_a_low", "afm_chain_low")                 # amendment of 2026-12-01: the same orders from LOW_MOMENT


def lirun_signs(structure, order: str) -> list[float]:
    """Starting sign of each Ru for one order of LiRuN (Pnma, four Ru: two slabs, at z near 1/4 and 3/4, each a
    ladder of two Ru rows at x = 1/4 and 3/4; each Ru has four Ru of the other row of its slab at 2.80 A and two of its
    own row along a at 2.95 A).
      fm:        all parallel
      afm_a:     the two rows of a slab opposite (the four 2.80 A neighbours opposite); the slabs alike
      afm_b:     each slab parallel; the two slabs opposite
      afm_c:     the two rows of a slab opposite, and the slabs in the other phase from afm_a
      afm_chain: (cell doubled along a) neighbours along a opposite; of the four 2.80 A neighbours, the two at +a/2
                 parallel and the two at -a/2 opposite (up up down down in steps of a/2 along x); the slabs alike
    Each slab is a slightly buckled, nearly triangular Ru net; the "rows" are bookkeeping for the cell.
    """
    order = order.removesuffix("_low")
    signs = []
    for site in structure:
        if site.specie.symbol != "Ru":
            signs.append(0.0)
            continue
        x, _, z = site.frac_coords % 1.0
        slab = 1 if z > 0.5 else -1
        if order == "afm_chain":
            signs.append(1.0 if x < 0.5 else -1.0)                   # the doubled cell's two a-halves
            continue
        row = 1 if x < 0.5 else -1                                   # x near 1/4: +1, near 3/4: -1
        signs.append(float({"fm": 1, "afm_a": row, "afm_b": slab, "afm_c": row * slab}[order]))
    ru = [s for s in signs if s]
    if order != "fm" and (sum(ru) != 0 or not ru):
        raise SystemExit(f"{order}: Ru signs are not compensated: {ru}")
    return signs


def cmd_build_lirun() -> None:
    """Inputs for the LiRuN magnetism gate (plan: docs/eph-candidate-reading.md, "LiRuN gate", 2026-12-01)."""
    d = WORK / "lirun"
    d.mkdir(parents=True, exist_ok=True)
    pp = WORK / "pp"
    pp.mkdir(exist_ok=True)
    for element in ("Li", "N", "Ru"):
        if not (pp / f"{element}_ONCV_PBE_sr.upf").is_file():
            shutil.copy(PP_LOCAL / f"{element}_ONCV_PBE_sr.upf", pp / f"{element}_ONCV_PBE_sr.upf")
    cell = mp_structure("mp-aaacgoop")
    if len(cell) != 12 or sum(s.specie.symbol == "Ru" for s in cell) != 4:
        raise SystemExit("expected the 12-site Pnma cell with 4 Ru")
    double = cell.copy()
    double.make_supercell([2, 1, 1])
    k_double = kmesh(double, 0.20)
    k = [2 * k_double[0], *k_double[1:]]                             # the same k-points in both cells
    plain = lambda s: s.specie.symbol  # noqa: E731
    (d / "nm.in").write_text(pw_text("nm", "scf", cell, plain, None, k))
    (d / "fm.in").write_text(pw_text("fm", "scf", cell, plain, {"Ru": START_MOMENT}, k))
    (d / "fm_low.in").write_text(pw_text("fm_low", "scf", cell, plain, {"Ru": LOW_MOMENT}, k))
    for order in LIRUN_ORDERS[2:] + LIRUN_LOW[1:]:
        start = LOW_MOMENT if order.endswith("_low") else START_MOMENT
        structure, mesh = (double, k_double) if order.startswith("afm_chain") else (cell, k)
        signs = lirun_signs(structure, order)
        label = {id(site): ("Ru1" if sign > 0 else "Ru2") if sign else site.specie.symbol
                 for site, sign in zip(structure, signs)}
        (d / f"{order}.in").write_text(pw_text(order, "scf", structure, lambda s: label[id(s)],
                                               {"Ru1": start, "Ru2": -start}, mesh))
    steps = [(f"{d}", order) for order in LIRUN_ORDERS + LIRUN_LOW]
    (WORK / "lirun-queue.sh").write_text(queue_script(steps, (f"{d}",), WORK / "lirun-queue.log"))
    print(json.dumps({"lirun_sites": len(cell), "k": k, "double_sites": len(double), "k_double": k_double}, indent=1))


def lirun_verdict(orders: dict) -> str:
    """The rule as amended before any result (docs/eph-candidate-reading.md, 2026-12-01)."""
    magnetic = [r for o, r in orders.items() if o != "nm" and r.get("minus_nm_mev_per_ru") is not None
                and r.get("moment_for_rule", 0) >= 0.2]
    if any(r["minus_nm_mev_per_ru"] <= -5 for r in magnetic):
        return "fail: an order has a Ru moment of 0.2 muB or more, 5 meV/Ru or more below NM"
    if not all(orders.get(o, {}).get("done") for o in LIRUN_ORDERS + LIRUN_LOW):
        return "incomplete"
    if any(-5 < r["minus_nm_mev_per_ru"] < -0.5 for r in magnetic):
        return "marginal: rerun nm and that order on 18x11x6 (9x11x6 doubled); the 2 meV/Ru rule applies to that rerun"
    return "pass"


def cmd_summarize_lirun(out_path: str | Path | None = None) -> dict:
    out: dict = {"plan": "docs/eph-candidate-reading.md (LiRuN gate, 2026-12-01, and its amendment)",
                 "lirun": orders_summary(WORK / "lirun", LIRUN_ORDERS + LIRUN_LOW, "Ru", 4, cell_moment=True)}
    out["lirun_verdict"] = lirun_verdict(out["lirun"])
    if out_path is None and out["lirun_verdict"] == "incomplete":
        sys.exit(f"the gate is incomplete; {OUT_LIRUN} is kept for the final summary (pass a scratch path to look)")
    write_summary(out, Path(out_path) if out_path else OUT_LIRUN)
    return out


if __name__ == "__main__":
    args = sys.argv[1:] or ["build"]
    if args == ["build"]:
        cmd_build()
    elif args == ["build-lirun"]:
        cmd_build_lirun()
    elif args[0] in ("summarize", "summarize-lirun") and len(args) <= 2 and all(args[1:]):
        {"summarize": cmd_summarize, "summarize-lirun": cmd_summarize_lirun}[args[0]](args[1] if len(args) == 2 else None)
    else:
        sys.exit("usage: gate_checks.py [build | build-lirun | summarize [out.json] | summarize-lirun [out.json]]")
