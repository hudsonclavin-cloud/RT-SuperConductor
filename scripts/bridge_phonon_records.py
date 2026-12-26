#!/usr/bin/env python3
"""From finished phonon chains (scripts/hpc/submit_phonon_chain.sh) to records the electron-phonon network can read.

    python scripts/bridge_phonon_records.py collect <chain folder>... --benchmark <zr6ga2ni chain folder>...
    python scripts/eph_gpu.py export-check data/raw/local/hazel-eph-<time>             # a bundle for predict
    python scripts/eph_gpu.py predict <that folder>/hazel-eph-check.npz --run runs/<finished run> \\
        --train-bundle <its bundle> --out runs/hazel-eph-check-<date>
    python scripts/bridge_phonon_records.py residuals <that folder> runs/hazel-eph-check-<date>/predictions.npz

scripts/eph_gpu.py learns from a table and structure files reduced from Alexandria's phonon release. collect writes our
own runs in that same form, read back by the same reader, into a new folder that git ignores:

  records.json   every folder given: its outcome, the reasons, and the numbers behind them
  check/         table.csv.gz and structures-hazel.jsonl.gz: results that count, to compare with a prediction
  train/         the same two files for the rows that may also be trained on (a subset of check/)

What a label is, read from the release itself (docs/eph-surrogate.md, "Our own phonon runs"): lambda, omega_log and
omega_2 are integrals of a2F at the 0.030 Ry broadening, not at the 0.020 Ry of report.json's headline; Tc is
Allen-Dynes at mu* = 0.10 with the strong-coupling factors f1 and f2, which report.json's Tc leaves out. So report.json
alone is not enough (no omega_2 and no structure), and a record is made from the chain folder's own files.

Outcomes, in the order they are tried:
  refused   the folder does not show a finished, full, consistent run at zero pressure. No number is kept.
  unstable  a mode below -5 cm-1. Kept as a record without lambda or Tc: the training rows are stable entries only and
            the network has no output for stability.
  held      a candidate, unless every benchmark run given here is one the repository has accepted (ACCEPTED_BENCHMARKS, empty
            today) and passes rule 1 of docs/hazel-candidates.md; or one whose ph.x threshold (tr2_ph) is looser than the
            benchmark's; or a result that eph_gpu.py's reader would drop. Not used.
  check     may be compared with a prediction, may not train; the reasons are listed.
  train     may do both.

A row trains only if a person has accepted it in <chain folder>/review.json ({"role": "candidate", "converged": true,
"accept_for_training": true, "reviewer": "..."}), its element set falls in the network's fit split, no release entry and
no other folder given here has the same structure, and it is not a benchmark. Compounds are matched by element ratios
and structure, never by formula text. A benchmark run that is not accepted is refused before its lambda is read.

A flag, kept in records.json, says when the label (the a2F integral) and matdyn.x's own simple sum differ by more than 5%:
lambda then rests on the lowest frequencies. It stops nothing, because in the release it goes with strong coupling.

Results for candidates are private (AGENTS.md). The output folder's name must start with hazel-eph-, which .gitignore and
scripts/check_hazel_privacy.py refuse; so must the --out folders of eph_gpu.py for what is made from it. Outcomes, reasons
and numbers go to records.json; the screen shows counts, file names and why a folder was refused, unless that reason says
something of the result. Needs numpy and pymatgen; run it where the Alexandria table is.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import eph_gpu as E  # noqa: E402
import phonon_chain_report as R  # noqa: E402

LABEL_BROADENING_RY = 0.030        # the release's labels (three of its files: median difference 0.05% or less)
LABEL_MU = 0.10
RY_IN_K = 157887.5                 # 1 Ry / k_B
BOHR = 0.529177210903
BENCHMARK, BENCHMARK_LAMBDA = "zr6ga2ni", (0.56, 0.84)      # rule 1: at 0.020 Ry
BENCHMARK_FORMULA = "Zr6Ga2Ni"
# The benchmark runs the repository has accepted, by their benchmark_fingerprint(). While this is empty every
# candidate is held, whatever a folder says. Only the owner adds a line, after rule 1 has been read the way
# docs/hazel-candidates.md says, and that document then names the same fingerprint (a test compares the two).
ACCEPTED_BENCHMARKS: tuple[str, ...] = ()
# The a2F integral (the label) over matdyn.x's simple sum of the same coupling (its lambda file). In 10,747 stable release
# rows within the reader's limits (41 of 93 files) the ratio is 0.249 to 9.49, and in six the sum is not positive.
LAMBDA_FLAG, RELEASE_LAMBDA_RATIO = 0.05, (0.24, 9.5)
MAX_PRESSURE_KBAR = 5.0            # chosen here, no test behind it; packages are relaxed to 0.1 kbar
FIELDS = ["mat_id", "formula", "composition", "imag", "lambda", "nsites", "tc_allen_dynes_mu010",
          "tc_allen_dynes_mu013", "tc_mcmillan_mu010", "tc_mcmillan_mu013", "w2av_k", "wlog_k"]


class Refused(Exception):
    """The folder does not show a result that counts. of_result: the reason says something of the result itself (only a
    run without an imaginary mode gets as far as its lambda, say), so it goes to records.json and not to the screen."""
    def __init__(self, reason: str, of_result: bool = False):
        super().__init__(reason)
        self.of_result = of_result


# ---------------------------------------------------------------------------
# The label: lambda, omega_log, omega_2 and Tc, as the release defines them

def read_a2f(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies (Ry) and total a2F from a matdyn.x a2F.dosN file, whose last line must give the lambda they add up to."""
    text, rows = text_of(path), []
    for line in text.splitlines():
        try:
            rows.append([float(x) for x in line.split()[:2]])
        except ValueError:                                     # the header, and the closing "lambda =" line
            continue
    data = np.array([r for r in rows if len(r) == 2], float)
    if len(data) < 10 or not np.isfinite(data).all():
        raise Refused(f"{path.name} holds no readable a2F")
    freq, a2f = data[:, 0], data[:, 1]
    written = number(text, "lambda")                           # matdyn.f90 adds over every frequency of the file
    if not written or abs(2 * float(np.sum(a2f / freq)) * (freq[1] - freq[0]) / written - 1) > 1e-3:
        raise Refused(f"{path.name} does not add up to the lambda on its last line: it was cut off or changed")
    return freq, a2f


def moments(freq: np.ndarray, a2f: np.ndarray) -> tuple[float, float, float]:
    """lambda, omega_log (K) and omega_2 (K) from a2F on an even grid; frequencies at or below zero are left out."""
    step, keep = freq[1] - freq[0], freq > 0
    w, y = freq[keep], a2f[keep]
    lam = float(2 * np.sum(y / w) * step)
    if not lam > 0:
        raise Refused("a2F gives no positive lambda")
    second = float(2 / lam * np.sum(y * w) * step)
    if not second > 0:
        raise Refused("a2F gives no positive mean square frequency")
    return lam, math.exp(float(2 / lam * np.sum(y * np.log(w) / w) * step)) * RY_IN_K, math.sqrt(second) * RY_IN_K


def allen_dynes_tc(lam: float, wlog: float, w2: float, mu: float) -> float | None:
    """The release's TcAllenDynes: the formula with f1 and f2. None where the formula has no Tc, as in the release."""
    if lam - mu * (1 + 0.62 * lam) <= 0:
        return None
    l1, l2 = 2.46 * (1 + 3.8 * mu), 1.82 * (1 + 6.3 * mu) * w2 / wlog
    f1 = (1 + (lam / l1) ** 1.5) ** (1 / 3)
    f2 = 1 + (w2 / wlog - 1) * lam ** 2 / (lam ** 2 + l2 ** 2)
    return f1 * f2 * R.allen_dynes(lam, wlog, mu)


# ---------------------------------------------------------------------------
# One chain folder

def text_of(path: Path) -> str:
    if not path.is_file():
        raise Refused(f"{path.name} is missing")
    return path.read_text(encoding="utf-8", errors="replace")


def number(text: str, key: str) -> float | None:
    found = re.search(rf"^[^!\n]*\b{re.escape(key)}\s*=\s*([-+\d.]+(?:[deDE][-+]?\d+)?)", text, re.M)
    return float(re.sub("[dD]", "e", found.group(1))) if found else None


def structure_from(scf_in: str, scf_out: str, formula: str):
    """The cell the run used, from its own scf.in, as a primitive cell (every release cell looked at is primitive)."""
    from pymatgen.core import Composition, Lattice, Structure
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer
    cell = re.search(r"^\s*CELL_PARAMETERS\s*[({]?\s*angstrom\s*[)}]?\s*\n((?:.*\n){3})", scf_in, re.M | re.I)
    nat = number(scf_in, "nat")
    sites = re.search(r"^\s*ATOMIC_POSITIONS\s*[({]?\s*crystal\s*[)}]?\s*\n((?:.*\n){%d})" % int(nat or 0), scf_in, re.M | re.I)
    if not cell or not sites or not nat:
        raise Refused("scf.in has no CELL_PARAMETERS angstrom with ATOMIC_POSITIONS crystal")
    try:
        lattice = Lattice([[float(x) for x in line.split()[:3]] for line in cell.group(1).splitlines()])
        rows = [line.split() for line in sites.group(1).splitlines()]
        structure = Structure(lattice, [re.match(r"[A-Z][a-z]?", r[0]).group(0) for r in rows],
                              [[float(x) for x in r[1:4]] for r in rows])
        same = structure.composition.fractional_composition.almost_equals(Composition(formula).fractional_composition, 0, 1e-3)
    except (ValueError, IndexError, AttributeError, TypeError) as problem:
        raise Refused(f"the structure in scf.in could not be read ({problem})") from None
    if not same:
        raise Refused("the atoms in scf.in are not in the ratios of package.json's formula")
    volume = re.search(r"unit-cell volume\s*=\s*([\d.]+)", scf_out)
    if not volume or abs(float(volume.group(1)) * BOHR ** 3 / structure.volume - 1) > 1e-3:
        raise Refused("scf.out does not show the cell volume of scf.in: they are not the same run")
    primitive = SpacegroupAnalyzer(structure, symprec=0.01).find_primitive()
    return primitive if primitive is not None and len(primitive) < len(structure) else structure


def saved_report(run: Path) -> dict:
    """The chain's report.json, checked against a fresh one. Only the mesh inside tmp/<prefix>.a2Fsave may come from the
    saved file, because tmp/ is large and usually stays on Hazel."""
    try:
        saved, fresh = json.loads(text_of(run / "report.json")), json.loads(json.dumps(R.report(run)))
    except (ValueError, IndexError, StopIteration, OSError) as problem:
        raise Refused(f"report.json could not be read or made again ({problem!r})", of_result=True) from None
    differ = sorted(k for k in {*saved, *fresh} - {"coupling_fit_mesh", "verdict"} if saved.get(k) != fresh.get(k))
    if differ:
        raise Refused(f"report.json differs from a fresh report of the folder in: {', '.join(differ)}", of_result=True)
    mesh, old = fresh["coupling_fit_mesh"], saved.get("coupling_fit_mesh") or {}
    if mesh["a2fsave_mesh"] is None and old.get("a2fsave_mesh"):
        fresh["coupling_fit_mesh"] = {**mesh, "a2fsave_mesh": old["a2fsave_mesh"], "read_from": "the saved report.json",
                                      "matches": old["a2fsave_mesh"] == mesh["scf_fit_mesh"]}
    return fresh


def joined_settings(folder: Path, run: Path, points: int) -> list[float]:
    """tr2_ph of every q-point of a joined run (scripts/join_phonon_q_points.py), after checking the join: every q-point is
    there once, from a finished ph.x 7.6 run, and each file is still the one that was joined."""
    try:
        join = json.loads((folder / "JOIN.json").read_text(encoding="utf-8"))
        rows = join["q_points"]
        if sorted(row["q_point"] for row in rows) != list(range(1, points + 1)):
            raise Refused(f"JOIN.json does not list each of the {points} q-points once")
        for row in rows:
            pieces, k = row["pieces"], row["q_point"]
            if row["version"] != R.VALIDATED_QE_VERSION or pieces["kept"] + pieces["converged"] != pieces["of"]:
                raise Refused(f"JOIN.json: q-point {k} is not a finished run of the validated version")
            for name, digest in row["files"].items():
                if not (run / name).is_file() or hashlib.sha256((run / name).read_bytes()).hexdigest() != digest:
                    raise Refused(f"run/{name} is missing or is not the file that was joined for q-point {k}")
        for name, digest in join["same_in_every_folder"].items():       # the inputs; the large files may stay on Hazel
            path = folder / name
            if (path.is_file() or not name.startswith(("run/tmp/", "pp/"))) and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise Refused(f"{name} is not the file the q-points shared when they were joined")
        return [float(row["settings"]["tr2_ph"].lower().replace("d", "e")) for row in rows]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as problem:
        raise Refused(f"JOIN.json could not be read ({problem!r})") from None


def same_compound(one: str, other: str) -> bool:
    """The same ratios of the same elements, however the two formulas are written. The tolerance is structure_from()'s, so a
    formula that is allowed to stand for these atoms counts as this compound."""
    import build_mp_candidates as M
    a, b = M.fractions(one) or {}, M.fractions(other) or {}
    return bool(a) and all(abs(a.get(el, 0) - b.get(el, 0)) <= 1e-3 for el in {*a, *b})


def benchmark_fingerprint(run: Path) -> str:
    """One SHA-256 over the files that say what a benchmark run gave and at what settings: report.json, ph.in and, for
    joined q-points, JOIN.json. The report alone would let the tr2_ph it was passed at be changed afterwards."""
    whole = hashlib.sha256()
    for path in (run / "report.json", run / "ph.in", run.parent / "JOIN.json"):
        whole.update(f"{path.name} {hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else 'absent'}\n".encode())
    return whole.hexdigest()


def read_chain(given: Path) -> dict:
    """What one chain folder shows, or Refused. Accepts the folder, its run/ or its report.json."""
    given = given.resolve()
    run = given if (given / "scf.in").is_file() else given / "run"
    if given.is_file():
        run = given.parent
        if not (run / "scf.in").is_file():
            raise Refused("a report.json alone is not enough: it has no omega_2 and no structure. Give the chain folder")
    folder = run.parent
    try:
        package = json.loads(text_of(folder / "package.json"))
        name, formula = str(package["name"]), str(package["formula"])
    except (ValueError, KeyError, TypeError) as problem:
        raise Refused(f"package.json could not be read ({problem!r})") from None
    # A benchmark run under another name would escape the benchmark's rules; another compound under its name would get them.
    if (name == BENCHMARK) != same_compound(formula, BENCHMARK_FORMULA):
        raise Refused(f"package.json must name {BENCHMARK_FORMULA} {BENCHMARK}, and only {BENCHMARK_FORMULA}")
    if name == BENCHMARK and (run / "report.json").is_file() and benchmark_fingerprint(run) not in ACCEPTED_BENCHMARKS:
        raise Refused(f"a {BENCHMARK} run that is not in ACCEPTED_BENCHMARKS (its fingerprint is {benchmark_fingerprint(run)}): "
                      "its lambda is not read here before the owner has accepted the run")
    report = saved_report(run)
    if report["mode"] != "full":
        raise Refused(f"mode is {report['mode']}: only full runs give a result")
    scf_in, scf_out, ph_in = text_of(run / "scf.in"), text_of(run / "scf.out"), text_of(run / "ph.in")
    for file in ("scf.out", "scf_fit.out"):
        text = text_of(run / file)
        if "convergence has been achieved" not in text or "convergence NOT achieved" in text:
            raise Refused(f"{file} does not show a converged ground state")
    first = text_of(run / f"{name}.dyn0").split()
    points = int(first[3]) if len(first) > 3 and first[3].isdigit() else 0
    if not points or report["q_point_files"] != points:
        raise Refused(f"{report['q_point_files']} q-point files for the {points} of {name}.dyn0")
    qe, joined = report["quantum_espresso"], (folder / "JOIN.json").is_file()
    unfinished = [f for f, o in qe["outputs"].items() if not o.get("finished") and not (joined and f == "ph.out")]
    if unfinished or not qe["is_quantum_espresso"] or not qe["matches_validated_version"]:
        raise Refused(f"not a finished chain of Quantum ESPRESSO {R.VALIDATED_QE_VERSION}"
                      + (f": {', '.join(unfinished)}" if unfinished else ""))
    tr2 = joined_settings(folder, run, points) if joined else [number(ph_in, "tr2_ph")]
    if None in tr2:
        raise Refused("ph.in gives no tr2_ph")
    pressure = report["scf_pressure_kbar"]
    if package.get("target_pressure_kbar") or pressure is None or abs(pressure) > MAX_PRESSURE_KBAR:
        raise Refused(f"not at zero pressure (or none printed; at most {MAX_PRESSURE_KBAR} kbar): the labels are, and the "
                      "network has no pressure input")
    structure = structure_from(scf_in, scf_out, formula)
    import build_mp_candidates as M
    from rt_superconductor.scratchnet.data import composition_key
    if report["imaginary_mode"] is None:
        raise Refused("no phonon frequency could be read")
    review = {}
    if (folder / "review.json").is_file():
        try:
            review = dict(json.loads((folder / "review.json").read_text(encoding="utf-8")))
        except (ValueError, TypeError):
            raise Refused("review.json could not be read") from None
    out = {"name": name, "folder": str(folder), "formula": formula, "unstable": report["imaginary_mode"],
           "composition": composition_key(M.fractions(structure.composition.formula.replace(" ", ""))),
           "nsites": len(structure), "structure": structure, "review": review, "joined": joined,
           "alexandria_id": package.get("alexandria_id"), "lowest_frequency_cm1": report["lowest_frequency_cm1"],
           "settings": {"tr2_ph_loosest": max(tr2), "functional": "PBE (the release: PBEsol)",
                        **{k: number(scf_in, k) for k in ("ecutwfc", "degauss")}, "el_ph_sigma": number(ph_in, "el_ph_sigma"),
                        "k": R.input_mesh(run / "scf.in"), "fit_k": R.input_mesh(run / "scf_fit.in"),
                        "q": [number(ph_in, f"nq{i}") for i in (1, 2, 3)]}}
    digest = hashlib.sha256()
    for path in sorted([run / "scf.in", *run.glob(f"{name}.dyn*"), *run.glob("a2F.dos*")]):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    out["mat_id"] = f"hazel-eph:{re.sub('[^a-z0-9]+', '-', name.lower())}:{digest.hexdigest()[:12]}"
    if not out["unstable"]:
        try:
            out.update(label_of(run, report))
        except Refused as problem:
            raise Refused(str(problem), of_result=True) from None
    return out


def label_of(run: Path, report: dict) -> dict:
    """The numbers of a run without an imaginary mode, in the release's terms."""
    if report["coupling_fit_mesh"]["matches"] is not True:
        raise Refused("the coupling is not shown to use the fit mesh (coupling_fit_mesh.matches is not true)")
    table = report["lambda_by_broadening"]
    index = next((i for i, row in enumerate(table) if abs(row["broadening_ry"] - LABEL_BROADENING_RY) < 1e-6), None)
    if index is None or "headline" not in report:
        raise Refused(f"the lambda file has no {LABEL_BROADENING_RY} Ry row")
    lam, wlog, w2 = moments(*read_a2f(run / f"a2F.dos{index + 1}"))
    summed = table[index]["lambda"]
    ratio = lam / summed if summed > 0 else None
    if ratio is not None and not RELEASE_LAMBDA_RATIO[0] <= ratio <= RELEASE_LAMBDA_RATIO[1]:
        raise Refused(f"lambda from a2F.dos{index + 1} and from the lambda file differ by more than in any release entry looked at")
    out = {"lambda": round(lam, 4), "wlog_k": round(wlog, 2), "w2av_k": round(w2, 2),
           "headline_lambda_0.020": report["headline"]["lambda"], "lambda_simple_sum": summed, "flags": []}
    if ratio is None or abs(ratio - 1) > LAMBDA_FLAG:
        out["flags"].append(f"lambda from a2F.dos{index + 1} and from the lambda file differ by more than {LAMBDA_FLAG:.0%}: it "
                            "rests on the lowest frequencies, or the two files are not from one run")
    for mu, tag in ((0.10, "mu010"), (0.13, "mu013")):
        tc = allen_dynes_tc(lam, wlog, w2, mu)
        out[f"tc_allen_dynes_{tag}"] = None if tc is None else round(tc, 4)
        out[f"tc_mcmillan_{tag}"] = None if tc is None else round(R.allen_dynes(lam, wlog, mu), 4)
    return out


# ---------------------------------------------------------------------------
# The release: duplicates

def same_structure(a, b) -> bool:
    from pymatgen.analysis.structure_matcher import StructureMatcher
    return bool(StructureMatcher().fit(a, b))


def same_ratios(a: str, b: str) -> bool:
    from rt_superconductor.scratchnet.data import parse_key
    a, b = parse_key(a), parse_key(b)
    return set(a) == set(b) and all(abs(a[el] - b[el]) < 0.005 for el in a)


def release_matches(rows: list[dict], folder: Path) -> int:
    """Put into each row's "same_as" the release entries (stable or not) with its structure. Returns how many entries were
    looked through: none without the release, or when its table has a header and no rows."""
    from pymatgen.core import Structure
    paths = sorted(folder.glob("structures-*.jsonl.gz"))
    if not (folder / "table.csv.gz").is_file() or not paths:
        return 0
    with gzip.open(folder / "table.csv.gz", "rt", newline="", encoding="utf-8") as handle:
        table = {r["mat_id"]: r for r in csv.DictReader(handle) if r["composition"]}.values()      # some are listed twice
    wanted: dict[str, list] = {}
    for row in rows:
        row["same_as"] = []
        for r in table:
            if r["mat_id"] == row["alexandria_id"] or same_ratios(r["composition"], row["composition"]):
                wanted.setdefault(r["mat_id"], []).append((row, r))
    for path in paths if wanted else []:
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                entry = json.loads(line)
                for row, r in wanted.pop(entry["mat_id"], []):
                    if r["mat_id"] == row["alexandria_id"] or same_structure(row["structure"], Structure.from_dict(entry["structure"])):
                        row["same_as"].append({k: r.get(k) for k in ("mat_id", "imag", "lambda", "wlog_k", "tc_allen_dynes_mu010")})
    if wanted:                                                 # a table row without its structure cannot be ruled out
        raise SystemExit(f"{folder}: no structure for {', '.join(sorted(wanted))}; reduce the release again")
    return len(table)


# ---------------------------------------------------------------------------
# Outcomes

def benchmark_problem(benchmarks: list[Path]) -> tuple[str | None, float]:
    """Why no candidate's number may be used yet (None if every benchmark run given is accepted and passes rule 1), and the
    loosest tr2_ph the benchmark was passed at. read_chain refuses a benchmark run that is not accepted."""
    if not benchmarks:
        return "no benchmark run was given (--benchmark)", 0.0
    loosest = math.inf
    for path in benchmarks:
        try:
            run = read_chain(path)
        except Refused as problem:
            return f"the benchmark run {path} is refused: {problem}", 0.0
        low, high = BENCHMARK_LAMBDA
        if run["name"] != BENCHMARK or run["unstable"] or not low <= run["headline_lambda_0.020"] <= high:
            return f"{path} is not a {BENCHMARK} run that passes rule 1", 0.0
        loosest = min(loosest, run["settings"]["tr2_ph_loosest"])
    return None, loosest


def reader_keeps(row: dict) -> bool:
    """Whether eph_gpu.py's own reader keeps the row (its limits on lambda and omega_log live there, not here)."""
    with tempfile.TemporaryDirectory() as scratch:
        write_rows(Path(scratch) / "x", [row])
        return row["mat_id"] in E.read_rows("include", Path(scratch) / "x")


def classify(rows: list[dict], benchmarks: list[Path], release: Path) -> dict:
    """Give every row that was not refused its outcome and reasons. Returns what holds for all of them."""
    problem, tr2 = benchmark_problem(benchmarks)
    searched = release_matches(rows, release)
    for row in rows:
        why = row["reasons"] = []
        is_benchmark = row["name"] == BENCHMARK or row["review"].get("role") == "benchmark"
        if row["unstable"]:
            row["outcome"] = "unstable"
            continue
        if row["name"] != BENCHMARK:                           # rule 1 holds for everything but the benchmark itself
            if problem:
                why.append(f"method not validated: {problem}")
            elif row["settings"]["tr2_ph_loosest"] > tr2 * (1 + 1e-9):
                why.append("method not validated: tr2_ph is looser than the benchmark's")
        if not reader_keeps(row):
            why.append("outside the limits of eph_gpu.py's reader")
        if why:
            row["outcome"] = "held"
            continue
        if is_benchmark:
            why.append("a benchmark never trains")
        review = row["review"]
        if not (review.get("role") == "candidate" and review.get("converged") is True
                and review.get("accept_for_training") is True and str(review.get("reviewer") or "").strip()):
            why.append("no person has accepted it for training (review.json)")
        split = E.split_of(row["composition"])
        if split != "fit":
            why.append(f"its element set is in the network's {split} split")
        if not searched:
            why.append(f"duplicates not looked for: no release table and structures in {release}")
        elif row["same_as"]:
            why.append(f"same structure as {', '.join(m['mat_id'] for m in row['same_as'])} of the release")
        twins = [other["mat_id"] for other in rows if other is not row and same_ratios(other["composition"], row["composition"])
                 and same_structure(other["structure"], row["structure"])]
        if twins:                                              # choosing between two results is a person's decision
            why.append(f"same structure as {', '.join(twins)}, also given here")
        row["outcome"] = "check" if why else "train"
    return {"candidates_held_because": problem, "release_entries_searched_for_duplicates": searched}


# ---------------------------------------------------------------------------
# Writing

def write_rows(folder: Path, rows: list[dict]) -> None:
    """A table and a structure file in the release's reduced form (scripts/alexandria_eph_2025.py)."""
    folder.mkdir(parents=True)
    with gzip.open(folder / "table.csv.gz", "wt", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows({**row, "imag": bool(row["unstable"])} for row in rows)
    with gzip.open(folder / "structures-hazel.jsonl.gz", "wt", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps({"mat_id": row["mat_id"], "structure": row["structure"].as_dict()}) + "\n")


def private_folder(out: Path) -> Path:
    """The output folder, refused unless it is new, carries the guarded name and is not one git would take."""
    out = out.resolve()
    if not out.name.startswith(E.PRIVATE_PREFIX):
        raise SystemExit(f"--out must be a folder whose name starts with {E.PRIVATE_PREFIX}: these results are private")
    if out.exists():
        raise SystemExit(f"{out} exists already; nothing is written over. Give a new --out")
    base = next(p for p in out.parents if p.is_dir())
    if shutil.which("git") is None:                            # an unzipped copy on a machine without git: nothing to commit
        return out
    inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=base, capture_output=True, text=True)
    if inside.returncode == 0 and subprocess.run(["git", "check-ignore", "-q", str(out / "records.json")], cwd=base).returncode != 0:
        raise SystemExit(f"git does not ignore {out}: use a folder under data/raw/local/")
    return out


def collect(folders: list[Path], benchmarks: list[Path], out: Path, release: Path) -> dict:
    out = private_folder(out)
    rows, records, refused = [], [], []
    for given in folders:
        try:
            row = read_chain(given)
            rows.append(row)
        except Refused as problem:
            row = {"folder": str(given), "outcome": "refused", "reasons": [str(problem)]}
            refused.append(f"refused {given}: {'the reason is in records.json' if problem.of_result else problem}")
        records.append(row)
    ids = [row["mat_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise SystemExit("the same run was given twice")
    common = classify(rows, benchmarks, release)
    out.mkdir(parents=True)
    write_rows(out / "check", [r for r in rows if r["outcome"] in ("check", "train")])
    write_rows(out / "train", [r for r in rows if r["outcome"] == "train"])
    note = {"private": "results for candidate compounds: AGENTS.md, do not commit", "made_by": "scripts/bridge_phonon_records.py",
            "label": f"a2F at {LABEL_BROADENING_RY} Ry; Allen-Dynes with f1 and f2 at mu* = {LABEL_MU}",
            "benchmark": [str(p) for p in benchmarks], **common, "records": [{k: v for k, v in r.items() if k != "structure"} for r in records]}
    (out / "records.json").write_text(json.dumps(note, indent=1) + "\n", encoding="utf-8")
    print(*refused, sep="\n", end="\n" if refused else "")     # no outcome beside a name: "unstable" is a result
    print(f"folders given: {len(records)}, refused: {len(refused)}; outcomes, reasons and numbers are in {out / 'records.json'} "
          "(private: do not commit)")
    if common["candidates_held_because"]:
        print("every candidate is held: no accepted benchmark run was given, or it does not pass (records.json says which)")
    return note


def residuals(folder: Path, predictions: Path, test_rows: Path) -> dict:
    """Calculation minus prediction for the rows of check/, beside the network's own errors on its test rows: the
    share of the 500 test rows of most similar ensemble spread whose error is smaller. For five or more rows, the mean
    offset over its standard error, taken from the test rows. Written beside the records; nothing is trained."""
    p, t = np.load(predictions, allow_pickle=False), np.load(test_rows, allow_pickle=False)
    known = E.read_rows("include", folder / "check")
    if "test_predictions_sha256" not in p.files or str(p["test_predictions_sha256"]) != hashlib.sha256(test_rows.read_bytes()).hexdigest():
        raise SystemExit(f"{test_rows} is not the test_predictions.npz of the run that made {predictions}: give that run's own "
                         "with --test-rows")
    if set(map(str, p["ids"])) != set(known) or list(p["target_names"]) != list(t["target_names"]):
        raise SystemExit(f"{predictions} was not made from {folder}")
    true = np.array([known[str(i)][1] for i in p["ids"]])
    diff, errors = true - p["pred"], t["true"] - t["pred"]
    rows = []
    for i, name in enumerate(p["ids"]):
        near = np.argsort(abs(t["ln1p_tc_spread"] - p["ln1p_tc_spread"][i]), kind="stable")[:500]
        rows.append({"mat_id": str(name), **{str(c): {"calculated_minus_predicted": round(float(diff[i, k]), 4), "share_of_test_errors_smaller":
                     round(float(np.mean(abs(errors[near, k]) < abs(diff[i, k]))), 3)} for k, c in enumerate(p["target_names"])}})
    out = {"rows": rows}
    if len(diff) >= 5:
        z = (diff.mean(axis=0) - errors.mean(axis=0)) / (errors.std(axis=0) / math.sqrt(len(diff)))
        out["mean_offset_in_standard_errors"] = {str(c): round(float(v), 2) for c, v in zip(p["target_names"], z)}
    path = folder / "residuals.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} rows compared; written to {path} (private: do not commit)")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("collect")
    one.add_argument("folders", type=Path, nargs="+", help="chain folders (each holds package.json and run/)")
    one.add_argument("--benchmark", type=Path, nargs="+", default=[], help=f"{BENCHMARK} chain folders; all must pass rule 1")
    one.add_argument("--out", type=Path, default=ROOT / "data/raw/local" / time.strftime(f"{E.PRIVATE_PREFIX}%Y%m%d-%H%M%S"))
    one.add_argument("--release", type=Path, default=E.EPH, help="the reduced Alexandria release, for the duplicate check")
    two = sub.add_parser("residuals")
    two.add_argument("folder", type=Path)
    two.add_argument("predictions", type=Path)
    two.add_argument("--test-rows", type=Path, default=ROOT / "data/benchmarks/local-gpu/eph-20261128/test_predictions.npz",
                     help="test_predictions.npz of the run that made the predictions")
    args = parser.parse_args(argv)
    if args.command == "collect":
        collect(args.folders, args.benchmark, args.out, args.release)
    else:
        residuals(args.folder, args.predictions, args.test_rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
