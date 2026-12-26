"""scripts/bridge_phonon_records.py: which phonon chains become records for the network, and what is in a record.

Every run here is made up (a made-up spectral function on a made-up cell); the only real numbers are four rows of the
published Alexandria release (2025.08.11, CC BY 4.0), used to check the Tc formula."""
import csv
import gzip
import hashlib
import json
import math
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import bridge_phonon_records as X  # noqa: E402
import eph_gpu as E  # noqa: E402
import phonon_chain_report as R  # noqa: E402

A = 3.2                                                          # a made-up CsCl cell
CELL = [[A, 0, 0], [0, A, 0], [0, 0, A]]
GRID = 400


def peak(lam: float, centre: float) -> tuple[np.ndarray, np.ndarray]:
    """A made-up a2F with a given lambda: one Gaussian peak, on matdyn.x's grid of bin centres (Ry)."""
    step = 2 * centre / GRID
    w = (np.arange(GRID) + 0.5) * step
    y = np.exp(-0.5 * ((w - centre) / (0.15 * centre)) ** 2)
    return w, y * lam / float(2 * np.sum(y / w) * step)


def program(name: str, body: str = "", version: str = "7.6") -> str:
    return (f"     Program {name} v.{version} starts on  1Jan2026\n     Number of MPI processes:   4\n{body}\n   JOB DONE.\n")


def lam_of(n: int) -> float:                                     # every broadening has its own lambda and frequency
    return 0.40 + 0.05 * n


def centre_of(n: int) -> float:
    return 0.0015 + 0.0001 * n


def pw(kmesh, cell=CELL, species=("Nb", "Al"), positions=((0, 0, 0), (0.5, 0.5, 0.5))) -> str:
    return "\n".join([" &system", "    ibrav = 0", f"    nat = {len(species)}", "    ecutwfc     = 90", "    degauss     = 0.02",
                      " /", "CELL_PARAMETERS angstrom", *(" " + " ".join(f"{v:.9f}" for v in row) for row in cell),
                      "ATOMIC_POSITIONS crystal", *(f" {s} " + " ".join(f"{v:.9f}" for v in p) for s, p in zip(species, positions)),
                      "K_POINTS automatic", " " + " ".join(map(str, kmesh)) + " 0 0 0", ""])


def rewrite_report(folder: Path) -> None:
    (folder / "run/report.json").write_text(json.dumps(R.report(folder / "run"), indent=1) + "\n")


def chain(root: Path, name="xx", formula="NbAl", species=("Nb", "Al"), cell=CELL, positions=((0, 0, 0), (0.5, 0.5, 0.5)),
          lowest=80.0, tr2="1.0d-18", lam=lam_of, mode="full", pressure=0.05, review=True, dirname=None) -> Path:
    """A finished chain folder, with the lines the real programs write (tests/fixtures/phonon has real ones)."""
    folder = root / (dirname or name)
    run = folder / "run"
    (run / "tmp").mkdir(parents=True)
    (folder / "package.json").write_text(json.dumps({"name": name, "formula": formula}))
    (folder / "CHAIN_MODE.txt").write_text(f"mode={mode}\n")
    (run / "scf.in").write_text(pw((8, 8, 8), cell, species, positions))
    (run / "scf_fit.in").write_text(pw((16, 16, 16), cell, species, positions))
    volume = abs(np.linalg.det(np.array(cell, float))) / X.BOHR ** 3
    ground = f"     unit-cell volume          = {volume:12.4f} (a.u.)^3\n     convergence has been achieved in   9 iterations\n"
    (run / "scf.out").write_text(program("PWSCF", ground + f"     Total force =     0.000010\n     (kbar)     P=  {pressure:8.2f}\n"))
    (run / "scf_fit.out").write_text(program("PWSCF", ground))
    (run / "ph.in").write_text(f" &inputph\n    tr2_ph   = {tr2}\n    nq1 = 2\n    nq2 = 1\n    nq3 = 1\n    el_ph_sigma  = 0.005\n /\n")
    for step, label in (("ph", "PHONON"), ("q2r", "Q2R"), ("matdyn", "MATDYN")):
        (run / f"{step}.out").write_text(program(label))
    (run / f"{name}.dyn0").write_text("   2   1   1\n   2\n   0.0 0.0 0.0\n   0.5 0.0 0.0\n")
    for k, q in ((1, "0.1"), (2, "0.5")):
        (run / f"{name}.dyn{k}").write_text(f"     q = (    {q}   0.000000000   0.000000000 )\n"
                                            f"     freq (    1) =       2.500000 [THz] =      {lowest + k - 1:.6f} [cm-1]\n")
    lines = ["", "  Electron-phonon coupling constant, lambda ", ""]
    for n in range(1, 11):
        w, y = peak(lam(n), centre_of(n))
        wlog = X.moments(w, y)[1]
        lines.append(f" Broadening {0.005 * n:8.4f} lambda {lam(n):12.4f} dos(Ef){1.5:8.4f} omega_ln [K]{wlog:12.4f}")
        rows = "\n".join(f"   {a:16.6E}{b:16.6E}{b:16.6E}" for a, b in zip(w, y))
        (run / f"a2F.dos{n}").write_text(f"\n # Eliashberg function a2F (per both spin)\n #  frequencies in Rydberg  \n"
                                         f" # DOS normalized to E in Rydberg: a2F_total, a2F(mode) \n\n{rows}\n  lambda = {lam(n)}   Delta = 1.0\n")
    (run / "lambda").write_text("\n".join(lines) + "\n")
    (run / f"tmp/{name}.a2Fsave").write_text("1 1\n 0.5\n 0.0 0.0 0.0\n 2.0\n 16 16 16\n")
    if review:
        (folder / "review.json").write_text(json.dumps({"role": "candidate", "converged": True, "accept_for_training": True,
                                                        "reviewer": "a person"}))
    rewrite_report(folder)
    return folder


def benchmark(root: Path, **changes) -> Path:
    """A made-up run under the benchmark's name whose lambda at 0.020 Ry is inside rule 1's band."""
    return chain(root, **{"name": "zr6ga2ni", "formula": "Zr6Ga2Ni", "species": ("Zr",) * 6 + ("Ga",) * 2 + ("Ni",),
                          "positions": tuple((i / 9, i * i / 81, 0.0) for i in range(9)), "lam": lambda n: 0.60 + 0.02 * n,
                          "review": False, **changes})


def entry(mat_id: str, structure, imag=False, composition=None):
    from rt_superconductor.scratchnet.data import composition_key
    fractions = {el.symbol: x for el, x in structure.composition.fractional_composition.items()}
    row = {"mat_id": mat_id, "formula": structure.composition.reduced_formula, "composition": composition or composition_key(fractions),
           "imag": imag, "lambda": "0.9", "wlog_k": "200", "nsites": len(structure), "tc_allen_dynes_mu010": "9.0"}
    return row, {"mat_id": mat_id, "structure": structure.as_dict()}


def release(root: Path, *entries) -> Path:
    """A made-up copy of the reduced release, in its own format."""
    from pymatgen.core import Lattice, Structure
    folder = root / "release"
    folder.mkdir(exist_ok=True)
    entries = entries or (entry("agm1", Structure(Lattice.cubic(4), ["Cu"], [[0, 0, 0]])),)
    with gzip.open(folder / "table.csv.gz", "wt", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(entries[0][0]))
        writer.writeheader()
        writer.writerows(row for row, _ in entries)
    with gzip.open(folder / "structures-000.jsonl.gz", "wt", encoding="utf-8") as handle:
        handle.writelines(json.dumps(s) + "\n" for _, s in entries)
    return folder


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collected(tmp_path, *folders, benchmarks=None, entries=(), with_release=True, out="hazel-eph-out", accepted=None):
    """The records of a run of the command. accepted: the folders whose fingerprint the repository is taken to have
    accepted (by default every folder given), because the real list is empty and would hold every candidate."""
    benchmarks = [benchmark(tmp_path / "b")] if benchmarks is None else benchmarks
    where = release(tmp_path, *entries) if with_release else tmp_path / "nowhere"
    accepted = [f for f in (*folders, *benchmarks) if (f / "run/report.json").is_file()] if accepted is None else accepted
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(X, "ACCEPTED_BENCHMARKS", tuple(X.benchmark_fingerprint(f / "run") for f in accepted))
        return X.collect(list(folders), benchmarks, tmp_path / out, where)["records"]


# ---------------------------------------------------------------------------
# The label

# mat_id, lambda, omega_log (K), omega_2 (K), TcAllenDynes and TcMcMillan at mu* = 0.10, as released (file 010)
PUBLISHED = [("agm005714464", 0.41144, 103.961, 126.532, 0.519, 0.511), ("agm005711592", 0.58229, 87.752, 130.951, 1.888, 1.83),
             ("agm006038696", 0.77484, 149.636, 243.404, 6.898, 6.56), ("agm001829492", 1.75679, 70.509, 89.302, 10.734, 9.218)]


@pytest.mark.parametrize("row", PUBLISHED, ids=lambda r: r[0])
def test_tc_is_the_releases_own_formula(row):
    _, lam, wlog, w2, allen_dynes, mcmillan = row
    assert X.allen_dynes_tc(lam, wlog, w2, 0.10) == pytest.approx(allen_dynes, abs=1e-3)
    assert R.allen_dynes(lam, wlog, 0.10) == pytest.approx(mcmillan, abs=1e-3)       # the report's Tc is the other one


def test_a_coupling_too_weak_for_the_formula_has_no_tc():
    assert X.allen_dynes_tc(0.104, 300, 320, 0.10) is None       # the release leaves agm071883949 (0.104) blank
    assert X.allen_dynes_tc(0.111, 300, 320, 0.10) is not None   # and gives agm072771737 (0.111) a zero


def test_moments_of_a_known_spectrum():
    w = (np.arange(1000) + 0.5) * 1e-5
    y = np.where(abs(w - 0.004) < 6e-6, 1.0, 0.0)                # one narrow line at 0.004 Ry
    lam, wlog, w2 = X.moments(np.concatenate([-w[:3][::-1], w]), np.concatenate([[9.0, 9.0, 9.0], y]))
    assert lam == pytest.approx(2 * np.sum(y / w) * 1e-5)
    assert wlog == pytest.approx(0.004 * 157887.5, rel=2e-3) and w2 == pytest.approx(0.004 * 157887.5, rel=2e-3)


def test_the_label_is_the_0_030_row_and_reads_back_through_the_networks_reader(tmp_path):
    folder = chain(tmp_path)
    collected(tmp_path, folder)
    rows = E.read_rows("include", tmp_path / "hazel-eph-out/train")
    (mat_id, (composition, targets)), = rows.items()
    lam, wlog, w2 = X.moments(*peak(lam_of(6), centre_of(6)))
    assert composition == "Al:0.500;Nb:0.500"
    assert targets[0] == pytest.approx(lam_of(6), abs=1e-3)
    assert targets[1] == pytest.approx(math.log(wlog), abs=1e-3)
    assert targets[2] == pytest.approx(math.log1p(X.allen_dynes_tc(lam, wlog, w2, 0.10)), abs=1e-3)
    headline = json.loads((folder / "run/report.json").read_text())["headline"]
    assert abs(headline["lambda"] - targets[0]) > 0.05           # the report's 0.020 Ry value is another number
    assert abs(math.log1p(headline["tc_allen_dynes_k_mu_0.10"]) - targets[2]) > 0.05


def test_the_structure_is_the_runs_own_cell_and_makes_a_graph(tmp_path):
    collected(tmp_path, chain(tmp_path))
    table = np.load(E.WEAK_BUNDLE, allow_pickle=False)
    index = {str(s): i for i, s in enumerate(table["elem_symbols"])}
    folder = tmp_path / "hazel-eph-out/train"
    (_, graph), = E.graphs_for(E.read_rows("include", folder), index, 1, folder)
    assert graph["sites"] == 2 and graph["volume_per_atom"] == pytest.approx(A ** 3 / 2, rel=1e-5)


def test_a_conventional_cell_is_stored_as_its_primitive_one(tmp_path):
    fcc = [(0, 0, 0), (0, .5, .5), (.5, 0, .5), (.5, .5, 0)]
    rock = chain(tmp_path, species=("Nb",) * 4 + ("Al",) * 4, cell=[[5, 0, 0], [0, 5, 0], [0, 0, 5]],
                 positions=fcc + [(x + .5, y, z) for x, y, z in fcc])
    row = X.read_chain(rock)
    assert row["nsites"] == 2 and row["structure"].volume == pytest.approx(125 / 4)


# ---------------------------------------------------------------------------
# What is refused

def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, (path, old)
    path.write_text(text.replace(old, new))


def cut(path: Path, first: int, last: int) -> None:
    """Keep the first lines of a file, and the last ones."""
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:first] + lines[len(lines) - last:]) + "\n")


def drop_line(path: Path, k: int) -> None:
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:k] + lines[k + 1:]) + "\n")


def drop_last_q(folder):
    (folder / "run/xx.dyn2").unlink()


REFUSALS = {
    "smoke": (lambda f: (f / "CHAIN_MODE.txt").write_text("mode=smoke\n"), "only full runs"),
    "no_mode": (lambda f: (f / "CHAIN_MODE.txt").unlink(), "mode is unknown"),
    "q_point_missing": (drop_last_q, "1 q-point files for the 2"),
    "ph_not_finished": (lambda f: edit(f / "run/ph.out", "JOB DONE.", ""), "not a finished chain.*ph.out"),
    "matdyn_not_run": (lambda f: (f / "run/matdyn.out").unlink(), "not a finished chain.*matdyn.out"),
    "other_version": (lambda f: edit(f / "run/ph.out", "v.7.6", "v.7.2"), "not a finished chain"),
    "scf_not_converged": (lambda f: edit(f / "run/scf.out", "convergence has been achieved in", "convergence NOT achieved after"), "converged ground state"),
    "fit_not_converged": (lambda f: edit(f / "run/scf_fit.out", "convergence has been achieved in", "convergence NOT achieved after"), "scf_fit.out does not show"),
    "coarse_coupling": (lambda f: edit(f / "run/tmp/xx.a2Fsave", "16 16 16", "8 8 8"), "fit mesh"),
    "mesh_unknown": (lambda f: (f / "run/tmp/xx.a2Fsave").unlink(), "fit mesh"),
    "no_mesh_anywhere": (lambda f: ((f / "run/tmp/xx.a2Fsave").unlink(), edit(f / "run/scf_fit.in", "K_POINTS automatic", "K_POINTS gamma")), "fit mesh"),
    "made_for_high_pressure": (lambda f: (f / "package.json").write_text('{"name": "xx", "formula": "NbAl", "target_pressure_kbar": 500.0}'), "zero pressure"),
    "under_stress": (lambda f: edit(f / "run/scf.out", "0.05", "-9.00"), "zero pressure"),
    "no_pressure": (lambda f: edit(f / "run/scf.out", "P= ", "Q= "), "zero pressure"),
    "other_formula": (lambda f: (f / "package.json").write_text('{"name": "xx", "formula": "Nb3Al"}'), "ratios"),
    "other_cell": (lambda f: edit(f / "run/scf.in", "3.200000000", "3.300000000"), "not the same run"),
    "lambda_far_too_high": (lambda f: edit(f / "run/lambda", "0.0300 lambda       0.7000", "0.0300 lambda       0.0700"), "more than in any release entry"),
    "lambda_far_too_low": (lambda f: edit(f / "run/lambda", "0.0300 lambda       0.7000", "0.0300 lambda       3.0000"), "more than in any release entry"),
    "a2f_cut_off": (lambda f: cut(f / "run/a2F.dos6", 150, 0), "a2F.dos6 does not add up"),
    "a2f_with_rows_missing": (lambda f: cut(f / "run/a2F.dos6", 200, 1), "a2F.dos6 does not add up"),
    "a2f_with_one_row_missing": (lambda f: drop_line(f / "run/a2F.dos6", 150), "a2F.dos6 does not add up"),
    "no_0_030_row": (lambda f: edit(f / "run/lambda", "Broadening   0.0300", "Broadening   0.0310"), "no 0.03 Ry row"),
    "a2f_missing": (lambda f: (f / "run/a2F.dos6").unlink(), "a2F.dos6 is missing"),
    "no_threshold": (lambda f: edit(f / "run/ph.in", "tr2_ph", "tr3_ph"), "tr2_ph"),
}


@pytest.mark.parametrize("case", REFUSALS)
def test_a_run_that_does_not_count_is_refused_and_leaves_no_number(tmp_path, case):
    change, message = REFUSALS[case]
    folder = chain(tmp_path)
    change(folder)
    rewrite_report(folder)                                       # the chain itself would have written this report
    with pytest.raises(X.Refused, match=message):
        X.read_chain(folder)
    record, = collected(tmp_path, folder)
    assert record["outcome"] == "refused" and set(record) == {"folder", "outcome", "reasons"}
    assert not E.read_rows("include", tmp_path / "hazel-eph-out/check")


# mat_id, released lambda, lambda of the release's own "broadening" table at 0.030 Ry: the smallest and the largest ratio in
# 10,747 stable entries within the reader's limits (2026-12-26, 41 of the 93 files)
WIDEST = [("agm006138857", 2.81854, 11.3275), ("agm002537420", 0.163214, 0.0172)]


@pytest.mark.parametrize("row", WIDEST, ids=lambda r: r[0])
def test_the_limits_on_the_two_lambdas_refuse_no_release_entry(row):
    low, high = X.RELEASE_LAMBDA_RATIO
    assert low < row[1] / row[2] < high
    assert low > 0.9 * WIDEST[0][1] / WIDEST[0][2] and high < 1.1 * WIDEST[1][1] / WIDEST[1][2]      # and no wider than needed


@pytest.mark.parametrize("summed, flagged", [("2.1000", True), ("1.7000", True), ("1.6700", False), ("1.6000", False), ("-0.0300", True), ("0.0000", True)])
def test_a_strong_coupling_whose_two_lambdas_differ_is_flagged_and_still_trains(tmp_path, summed, flagged):
    folder = chain(tmp_path, lam=lambda n: 1.0 + 0.1 * n)        # 1.6 at 0.030 Ry
    edit(folder / "run/lambda", "0.0300 lambda       1.6000", f"0.0300 lambda {summed:>12}")
    rewrite_report(folder)
    record, = collected(tmp_path, folder)
    assert record["outcome"] == "train" and record["lambda"] == pytest.approx(1.6, abs=1e-3)
    assert record["lambda_simple_sum"] == float(summed) and bool(record["flags"]) == flagged
    assert not flagged or "rests on the lowest frequencies" in record["flags"][0]


def test_the_made_up_run_itself_is_accepted_by_all_three_paths(tmp_path):
    folder = chain(tmp_path)
    ids = {X.read_chain(path)["mat_id"] for path in (folder, folder / "run", folder / "run/report.json")}
    assert len(ids) == 1


def test_a_report_alone_is_refused_with_the_reason(tmp_path):
    folder = chain(tmp_path)
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copy(folder / "run/report.json", alone / "report.json")
    with pytest.raises(X.Refused, match="omega_2 and no structure"):
        X.read_chain(alone / "report.json")


def test_a_report_that_does_not_match_its_folder_is_refused(tmp_path):
    folder = chain(tmp_path)
    edit(folder / "run/report.json", '"lowest_frequency_cm1": 80.0', '"lowest_frequency_cm1": 81.0')
    with pytest.raises(X.Refused, match="differs from a fresh report.*lowest_frequency_cm1"):
        X.read_chain(folder)


def test_without_tmp_the_mesh_is_taken_from_the_report_the_chain_wrote(tmp_path):
    folder = chain(tmp_path)                                     # tmp/ stays on Hazel; the report was made beside it
    shutil.rmtree(folder / "run/tmp")
    assert X.read_chain(folder)["lambda"] == pytest.approx(lam_of(6), abs=1e-3)
    edit(folder / "run/scf_fit.in", "16 16 16", "24 24 24")      # but not if it was made for another fit mesh
    with pytest.raises(X.Refused, match="fit mesh"):
        X.read_chain(folder)


def test_the_saved_report_cannot_vouch_for_a_mesh_it_shows_as_different(tmp_path):
    folder = chain(tmp_path)
    shutil.rmtree(folder / "run/tmp")
    report = json.loads((folder / "run/report.json").read_text())
    report["coupling_fit_mesh"]["a2fsave_mesh"] = [8, 8, 8]      # "matches" still says true
    (folder / "run/report.json").write_text(json.dumps(report))
    with pytest.raises(X.Refused, match="fit mesh"):
        X.read_chain(folder)


# ---------------------------------------------------------------------------
# Unstable, held, compared, trained

def test_an_unstable_run_is_a_record_without_lambda_and_never_a_row(tmp_path):
    record, = collected(tmp_path, chain(tmp_path, lowest=-30.0))
    assert record["outcome"] == "unstable" and record["lowest_frequency_cm1"] == -30.0
    assert not [k for k in record if "lambda" in k or "wlog" in k or k.startswith("tc_")]
    for part in ("check", "train"):
        with gzip.open(tmp_path / f"hazel-eph-out/{part}/table.csv.gz", "rt") as handle:
            assert not list(csv.DictReader(handle))


def test_a_mode_just_above_the_limit_is_not_unstable(tmp_path):
    record, = collected(tmp_path, chain(tmp_path, lowest=-4.9))
    assert record["outcome"] == "train"


BENCHMARKS = {
    "none": (None, "no benchmark run was given"),
    "lambda_outside_the_band": ({"lam": lambda n: 0.90}, "not a zr6ga2ni run that passes rule 1"),
    "in_the_band_at_0.030_ry_only": ({"lam": lambda n: 0.98 - 0.03 * n}, "not a zr6ga2ni run that passes rule 1"),
    "unstable": ({"lowest": -20.0}, "not a zr6ga2ni run that passes rule 1"),
    "another_compound": ({"name": "other", "formula": "NbAl", "species": ("Nb", "Al"), "positions": ((0, 0, 0), (0.5, 0.5, 0.5))},
                         "not a zr6ga2ni run that passes rule 1"),
    "under_another_name": ({"name": "other"}, "package.json must name Zr6Ga2Ni zr6ga2ni"),
    "smoke": ({"mode": "smoke"}, "is refused: mode is smoke"),
    "stricter_than_the_candidate": ({"tr2": "1.0d-20"}, "tr2_ph is looser than the benchmark's"),
}


@pytest.mark.parametrize("case", BENCHMARKS)
def test_no_candidate_number_is_used_until_the_benchmark_passes(tmp_path, case):
    changes, message = BENCHMARKS[case]
    given = [] if changes is None else [benchmark(tmp_path / "b", **changes)]
    record, = collected(tmp_path, chain(tmp_path), benchmarks=given)
    assert record["outcome"] == "held" and message in record["reasons"][0]
    assert not E.read_rows("include", tmp_path / "hazel-eph-out/check")


def test_every_benchmark_run_given_must_pass(tmp_path):
    good, bad = benchmark(tmp_path / "b"), benchmark(tmp_path / "c", lam=lambda n: 0.90)
    record, = collected(tmp_path, chain(tmp_path), benchmarks=[good, bad])
    assert record["outcome"] == "held"


def test_the_repositorys_own_list_holds_a_candidate_whatever_the_benchmark_folder_says(tmp_path):
    folder, passes = chain(tmp_path), benchmark(tmp_path / "b")  # it passes every other check: see the tests above
    X.collect([folder], [passes], tmp_path / "hazel-eph-out", release(tmp_path))                     # the real list
    note = json.loads((tmp_path / "hazel-eph-out/records.json").read_text())
    assert note["records"][0]["outcome"] == "held" and "ACCEPTED_BENCHMARKS" in note["candidates_held_because"]
    assert not E.read_rows("include", tmp_path / "hazel-eph-out/check")


def test_each_benchmark_run_given_must_be_an_accepted_one(tmp_path):
    good, other = benchmark(tmp_path / "b"), benchmark(tmp_path / "c", lam=lambda n: 0.61 + 0.02 * n)
    assert collected(tmp_path, chain(tmp_path), benchmarks=[good, other], out="hazel-eph-1")[0]["outcome"] == "train"
    held, = collected(tmp_path, tmp_path / "xx", benchmarks=[good, other], accepted=[good], out="hazel-eph-2")
    assert held["outcome"] == "held" and str(other) in held["reasons"][0]


def test_an_accepted_run_is_known_by_every_byte_of_its_report(tmp_path):
    good = benchmark(tmp_path / "b")
    before = X.benchmark_fingerprint(good / "run")
    (good / "run/report.json").write_bytes((good / "run/report.json").read_bytes().replace(b"\n", b"\r\n") + b" ")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(X, "ACCEPTED_BENCHMARKS", (before,))
        with pytest.raises(X.Refused, match="not in ACCEPTED_BENCHMARKS"):
            X.read_chain(good)
        patch.setattr(X, "ACCEPTED_BENCHMARKS", (X.benchmark_fingerprint(good / "run"),))
        assert X.read_chain(good)["name"] == "zr6ga2ni"


@pytest.mark.parametrize("file", ["run/ph.in", "JOIN.json"])
def test_an_accepted_run_is_known_by_its_settings_too(tmp_path, file):
    good = benchmark(tmp_path / "b")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(X, "ACCEPTED_BENCHMARKS", (X.benchmark_fingerprint(good / "run"),))
        assert X.read_chain(good)["name"] == "zr6ga2ni"
        path = good / file                                   # a looser tr2_ph written in later, or a join that was not there
        path.write_text(path.read_text().replace("tr2_ph", "tr2_ph = 1.0d-10 ! ") if path.is_file() else "{}")
        with pytest.raises(X.Refused, match="not in ACCEPTED_BENCHMARKS .its fingerprint is [0-9a-f]{64}"):
            X.read_chain(good)


def test_a_candidate_in_a_folder_with_the_benchmarks_name_is_refused_without_a_fingerprint(tmp_path, capsys):
    folder = chain(tmp_path, name="zr6ga2ni")                                              # NbAl under the benchmark's name
    record, = collected(tmp_path, folder, benchmarks=[], accepted=[])
    assert record["outcome"] == "refused" and "package.json must name Zr6Ga2Ni zr6ga2ni" in record["reasons"][0]
    assert not re.search("[0-9a-f]{64}", json.dumps(record) + capsys.readouterr().out)


@pytest.mark.parametrize("formula", ["Ni1Ga2Zr6", "Zr6Ga2NiH0.001", "Zr6Ga2Ni0.995"])     # each may stand for the atoms of scf.in
def test_the_benchmark_under_another_name_is_refused_before_its_lambda_is_read(tmp_path, monkeypatch, formula):
    folder = benchmark(tmp_path / "b", name="other", formula=formula, review=True)          # else it would train as a candidate
    monkeypatch.setattr(R, "report", lambda run: pytest.fail("the report was made, so lambda was read"))
    record, = collected(tmp_path, folder, benchmarks=[], accepted=[])
    assert record["outcome"] == "refused" and set(record) == {"folder", "outcome", "reasons"}


def test_a_compound_is_known_by_its_elements_and_ratios_not_by_its_text():
    assert all(X.same_compound(f, "Zr6Ga2Ni") for f in ("Zr6Ga2Ni", "Ni1Ga2Zr6", "Zr12 Ga4 Ni2"))
    assert not any(X.same_compound(f, "Zr6Ga2Ni") for f in ("Zr6Ga2Co", "Zr6GaNi2", "Zr6Ga2", "Zr6Ga2NiH", "", "?"))


def test_the_lambda_of_a_benchmark_run_that_is_not_accepted_is_not_read(tmp_path, monkeypatch):
    folder = benchmark(tmp_path / "b")
    monkeypatch.setattr(R, "report", lambda run: pytest.fail("the report was made, so lambda was read"))
    record, = collected(tmp_path, folder, benchmarks=[], accepted=[])
    assert record["outcome"] == "refused" and set(record) == {"folder", "outcome", "reasons"}


def test_every_accepted_benchmark_is_recorded_in_the_document_that_holds_the_rule():
    text = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    assert isinstance(X.ACCEPTED_BENCHMARKS, tuple)
    assert not [h for h in X.ACCEPTED_BENCHMARKS if not re.fullmatch("[0-9a-f]{64}", h) or h not in text]


def test_the_benchmark_may_be_compared_and_never_trains(tmp_path):
    folder = benchmark(tmp_path / "b")
    (folder / "review.json").write_text(json.dumps({"role": "candidate", "converged": True, "accept_for_training": True, "reviewer": "x"}))
    record, = collected(tmp_path, folder, benchmarks=[])
    assert record["outcome"] == "check" and "a benchmark never trains" in record["reasons"]


@pytest.mark.parametrize("change", [None, {"role": "benchmark"}, {"role": "tools_check"}, {"converged": "yes"},
                                    {"accept_for_training": False}, {"reviewer": "  "}, {"reviewer": None}])
def test_only_a_run_that_a_person_accepted_trains(tmp_path, change):
    folder = chain(tmp_path, review=change is not None)
    if change:
        review = json.loads((folder / "review.json").read_text())
        (folder / "review.json").write_text(json.dumps({**review, **change}))
    record, = collected(tmp_path, folder)
    assert record["outcome"] == "check" and "no person has accepted it for training (review.json)" in record["reasons"]
    assert not E.read_rows("include", tmp_path / "hazel-eph-out/train")


@pytest.mark.parametrize("species", [("Nb", "N"), ("Ti", "B"), ("Hf", "N"), ("Zr", "B"), ("Mo", "N"), ("Ta", "C"), ("V", "Sn")])
def test_a_held_out_element_set_never_trains(tmp_path, species):
    record, = collected(tmp_path, chain(tmp_path, species=species, formula="".join(species)))
    split = E.split_of(record["composition"])
    assert record["outcome"] == ("train" if split == "fit" else "check")
    assert (f"its element set is in the network's {split} split" in record["reasons"]) == (split != "fit")


def test_the_cases_above_include_each_split():
    assert {E.split_of(f"{a}:0.5;{b}:0.5") for a, b in (("N", "Nb"), ("B", "Ti"), ("Hf", "N"), ("B", "Zr"), ("Mo", "N"), ("C", "Ta"),
                                                        ("Sn", "V"))} == {"fit", "valid", "test"}


def cscl(a=A, species=("Nb", "Al"), scale=1):
    from pymatgen.core import Lattice, Structure
    structure = Structure(Lattice.cubic(a), list(species), [[0, 0, 0], [0.5, 0.5, 0.5]])
    return structure * (scale, 1, 1)


def test_a_structure_of_the_release_is_a_duplicate_however_it_is_written(tmp_path):
    row, structure = entry("agm77", cscl(a=3.27, scale=2))       # another volume, a doubled cell
    row["formula"] = "Al2Nb2"                                    # and another way to write the formula
    record, = collected(tmp_path, chain(tmp_path), entries=[(row, structure)])
    assert record["outcome"] == "check" and "same structure as agm77 of the release" in record["reasons"]
    assert record["same_as"][0]["lambda"] == "0.9"               # the released value, for the offset between the two methods


def test_a_release_entry_listed_twice_is_named_once(tmp_path):
    record, = collected(tmp_path, chain(tmp_path), entries=[entry("agm77", cscl()), entry("agm77", cscl())])
    assert [m["mat_id"] for m in record["same_as"]] == ["agm77"]


def test_an_unstable_release_entry_with_the_same_structure_also_stops_training(tmp_path):
    record, = collected(tmp_path, chain(tmp_path), entries=[entry("agm78", cscl(), imag=True)])
    assert record["outcome"] == "check" and record["same_as"][0]["imag"] == "True"


def test_another_structure_with_the_same_ratios_is_not_a_duplicate(tmp_path):
    from pymatgen.core import Lattice, Structure
    rock_salt = Structure.from_spacegroup("Fm-3m", Lattice.cubic(5), ["Nb", "Al"], [[0, 0, 0], [.5, .5, .5]])
    record, = collected(tmp_path, chain(tmp_path), entries=[entry("agm79", rock_salt), entry("agm80", cscl(species=("Nb", "N")))])
    assert record["outcome"] == "train" and record["same_as"] == []


def test_a_package_made_from_a_release_entry_is_a_duplicate_by_its_id(tmp_path):
    from pymatgen.core import Lattice, Structure
    folder = chain(tmp_path)
    (folder / "package.json").write_text('{"name": "xx", "formula": "NbAl", "alexandria_id": "agm81"}')
    other = Structure.from_spacegroup("Fm-3m", Lattice.cubic(5), ["Nb", "Al"], [[0, 0, 0], [.5, .5, .5]])
    record, = collected(tmp_path, folder, entries=[entry("agm81", other)])
    assert record["outcome"] == "check" and "same structure as agm81 of the release" in record["reasons"]


def test_without_the_release_nothing_trains(tmp_path):
    record, = collected(tmp_path, chain(tmp_path), with_release=False)
    assert record["outcome"] == "check" and "duplicates not looked for" in record["reasons"][0]


def test_a_release_table_without_rows_is_not_a_search(tmp_path):
    folder = chain(tmp_path)
    where = release(tmp_path)
    with gzip.open(where / "table.csv.gz", "rt", encoding="utf-8") as handle:
        header = handle.readline()
    with gzip.open(where / "table.csv.gz", "wt", encoding="utf-8") as handle:
        handle.write(header)
    assert X.release_matches([X.read_chain(folder)], where) == 0
    good = benchmark(tmp_path / "b")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(X, "ACCEPTED_BENCHMARKS", (X.benchmark_fingerprint(good / "run"),))
        note = X.collect([folder], [good], tmp_path / "hazel-eph-out", where)
    assert note["release_entries_searched_for_duplicates"] == 0
    assert note["records"][0]["outcome"] == "check" and "duplicates not looked for" in note["records"][0]["reasons"][0]


def test_a_release_row_without_its_structure_stops_the_command(tmp_path):
    good = entry("agm82", cscl())
    with pytest.raises(SystemExit, match="no structure for agm82"):
        collected(tmp_path, chain(tmp_path), entries=[good, (dict(good[0], mat_id="agm82"), {"mat_id": "agm83", "structure": {}})][1:])


def test_compounds_are_compared_by_ratio_and_element():
    assert X.same_ratios("Al:0.333;Nb:0.667", "Al:0.330;Nb:0.670")
    assert not X.same_ratios("Al:0.333;Nb:0.667", "Al:0.400;Nb:0.600")
    assert not X.same_ratios("Al:0.333;Nb:0.667", "Al:0.333;Ta:0.667")
    assert not X.same_ratios("Al:0.500;Nb:0.500", "Al:0.500;Nb:0.499;O:0.001")


def test_two_runs_of_one_structure_leave_the_choice_to_a_person(tmp_path):
    one, two = chain(tmp_path), chain(tmp_path, dirname="second", lam=lambda n: 0.41 + 0.05 * n)
    records = collected(tmp_path, one, two)
    assert [r["outcome"] for r in records] == ["check", "check"]
    assert all("also given here" in r["reasons"][0] for r in records)


def test_the_same_run_given_twice_stops_the_command(tmp_path):
    folder = chain(tmp_path)
    with pytest.raises(SystemExit, match="given twice"):
        collected(tmp_path, folder, folder)


def test_a_result_the_networks_reader_would_drop_is_held(tmp_path):
    record, = collected(tmp_path, chain(tmp_path, lam=lambda n: 6.0 + n))
    assert record["outcome"] == "held" and "outside the limits of eph_gpu.py's reader" in record["reasons"]


# ---------------------------------------------------------------------------
# A joined run

def join(folder: Path) -> Path:
    """Turn the made-up run into the folder scripts/join_phonon_q_points.py leaves: no ph.out, and a JOIN.json."""
    run = folder / "run"
    (run / "ph.out").unlink()
    digest = lambda name: hashlib.sha256((folder / name).read_bytes()).hexdigest()  # noqa: E731
    record = {"made_by": "scripts/join_phonon_q_points.py", "same_in_every_folder": {
                  "run/scf.in": digest("run/scf.in"), "run/xx.dyn0": digest("run/xx.dyn0"), "run/tmp/xx.a2Fsave": digest("run/tmp/xx.a2Fsave"),
                  "pp/Nb.upf": "0" * 64},
              "q_points": [{"q_point": k, "version": "7.6", "pieces": {"kept": 1, "converged": 2, "of": 3},
                            "settings": {"tr2_ph": t}, "files": {f"xx.dyn{k}": digest(f"run/xx.dyn{k}")}} for k, t in ((1, "1.0d-18"), (2, "1.0d-14"))]}
    (folder / "JOIN.json").write_text(json.dumps(record))
    rewrite_report(folder)
    return folder


def change_join(folder, change):
    record = json.loads((folder / "JOIN.json").read_text())
    change(record)
    (folder / "JOIN.json").write_text(json.dumps(record))


def test_a_joined_run_counts_and_carries_its_loosest_threshold(tmp_path):
    row = X.read_chain(join(chain(tmp_path)))
    assert row["joined"] and row["settings"]["tr2_ph_loosest"] == 1e-14 and "lambda" in row


def test_a_run_without_ph_out_that_was_not_joined_is_refused(tmp_path):
    folder = join(chain(tmp_path))
    (folder / "JOIN.json").unlink()
    with pytest.raises(X.Refused, match="not a finished chain.*ph.out"):
        X.read_chain(folder)


JOINS = {
    "a_file_changed": (lambda f: edit(f / "run/xx.dyn2", "81.000000", "90.000000"), "is not the file that was joined for q-point 2"),
    "an_input_changed": (lambda f: edit(f / "run/scf.in", "= 90", "= 60"), "run/scf.in is not the file the q-points shared"),
    "a_q_point_missing": (lambda f: change_join(f, lambda r: r["q_points"].pop()), "each of the 2 q-points once"),
    "a_q_point_twice": (lambda f: change_join(f, lambda r: r["q_points"][1].update(q_point=1)), "each of the 2 q-points once"),
    "a_piece_open": (lambda f: change_join(f, lambda r: r["q_points"][0]["pieces"].update(converged=1)), "q-point 1 is not a finished run"),
    "another_version": (lambda f: change_join(f, lambda r: r["q_points"][0].update(version="7.2")), "q-point 1 is not a finished run"),
    "no_settings": (lambda f: change_join(f, lambda r: r["q_points"][0].pop("settings")), "JOIN.json could not be read"),
}


@pytest.mark.parametrize("case", JOINS)
def test_a_join_that_cannot_be_trusted_is_refused(tmp_path, case):
    change, message = JOINS[case]
    folder = join(chain(tmp_path))
    change(folder)
    rewrite_report(folder)
    with pytest.raises(X.Refused, match=message):
        X.read_chain(folder)


# ---------------------------------------------------------------------------
# Privacy, and the comparison with a prediction

def test_the_output_must_carry_the_guarded_name_and_be_new(tmp_path):
    folder = chain(tmp_path)
    with pytest.raises(SystemExit, match="starts with hazel-eph-"):
        X.collect([folder], [], tmp_path / "records", tmp_path)
    (tmp_path / "hazel-eph-old").mkdir()
    with pytest.raises(SystemExit, match="exists already"):
        X.collect([folder], [], tmp_path / "hazel-eph-old", tmp_path)
    assert not (tmp_path / "records").exists() and not list((tmp_path / "hazel-eph-old").iterdir())


@pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
def test_an_output_folder_git_would_take_is_refused(tmp_path):
    import subprocess
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    with pytest.raises(SystemExit, match="git does not ignore"):
        X.private_folder(repo / "sub/hazel-eph-x")
    (repo / ".gitignore").write_text((ROOT / ".gitignore").read_text())
    assert X.private_folder(repo / "sub/hazel-eph-x") == (repo / "sub/hazel-eph-x").resolve()


def test_a_machine_without_git_can_still_collect(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert X.private_folder(tmp_path / "hazel-eph-x") == (tmp_path / "hazel-eph-x").resolve()


def test_the_default_output_is_in_the_ignored_private_folder(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(X, "collect", lambda folders, benchmarks, out, release: seen.update(out=out))
    assert X.main(["collect", str(tmp_path)]) == 0
    assert seen["out"].parent == ROOT / "data/raw/local" and seen["out"].name.startswith("hazel-eph-")


OUTCOMES = {"train": {}, "unstable": {"lowest": -33.0}, "check": {"review": False}, "held": {"lam": lambda n: 6.0 + n},
            "another lambda": {"lam": lambda n: 1.2 + 0.05 * n, "lowest": 40.0}}


def test_the_screen_is_the_same_whatever_came_out(tmp_path, capsys):
    said = {}
    for k, (outcome, changes) in enumerate(OUTCOMES.items()):
        where = tmp_path / str(k)
        record, = collected(where, chain(where, **changes))
        assert record["outcome"] == {"another lambda": "train"}.get(outcome, outcome)
        said[outcome] = capsys.readouterr().out.replace(str(where), "")
    assert len(set(said.values())) == 1, said
    assert "folders given: 1, refused: 0" in said["train"] and "records.json" in said["train"]


def test_a_reason_that_says_something_of_the_result_stays_off_the_screen(tmp_path, capsys):
    """Only a run without an imaginary mode is asked for its coupling, so a refusal over the coupling says "stable"."""
    plain, coupling, changed, unreadable = (chain(tmp_path, dirname=f"folder{k}") for k in range(4))
    (plain / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    edit(coupling / "run/tmp/xx.a2Fsave", "16 16 16", "8 8 8")
    for folder in (plain, coupling):
        rewrite_report(folder)
    edit(changed / "run/report.json", '"imaginary_mode": false', '"imaginary_mode": true')
    edit(unreadable / "run/lambda", "0.0200 lambda       0.6000", "0.0200 lambda       0.6.77")
    records = collected(tmp_path, plain, coupling, changed, unreadable)
    lines = capsys.readouterr().out.splitlines()
    assert [r["outcome"] for r in records] == ["refused"] * 4
    assert lines[0] == f"refused {plain}: mode is smoke: only full runs give a result"
    assert lines[1:4] == [f"refused {f}: the reason is in records.json" for f in (coupling, changed, unreadable)]
    assert "fit mesh" in records[1]["reasons"][0] and "imaginary_mode" in records[2]["reasons"][0] and "0.6.77" in records[3]["reasons"][0]
    assert "folders given: 4, refused: 4" in lines[4]


def test_the_screen_says_that_candidates_are_held_and_not_why(tmp_path, capsys):
    collected(tmp_path, chain(tmp_path), benchmarks=[benchmark(tmp_path / "b", lowest=-20.0)])
    said = capsys.readouterr().out
    assert "every candidate is held" in said and "unstable" not in said and str(tmp_path / "b") not in said


def test_residuals_place_an_error_among_the_networks_own_test_errors(tmp_path):
    collected(tmp_path, chain(tmp_path))
    folder = tmp_path / "hazel-eph-out"
    (mat_id, (_, targets)), = E.read_rows("include", folder / "check").items()
    names, rng = np.array(E.TARGETS), np.random.default_rng(0)
    pred = np.array([targets]) - [[0.0, 0.2, 5.0]]               # right, one standard deviation off, far off
    noise = rng.normal(0, 0.2, (3000, 3))
    noise[1000:] *= 100                                          # test rows with another spread must not count
    np.savez(tmp_path / "t.npz", true=noise, pred=np.zeros((3000, 3)), ln1p_tc_spread=np.repeat([0.1, 9.0, 9.0], 1000), target_names=names)
    np.savez(tmp_path / "u.npz", true=2 * noise, pred=np.zeros((3000, 3)), ln1p_tc_spread=np.repeat([0.1, 9.0, 9.0], 1000), target_names=names)
    made = dict(ids=np.array([mat_id]), pred=pred, ln1p_tc_spread=np.array([0.1]), target_names=names)
    np.savez(tmp_path / "p.npz", **made, test_predictions_sha256=np.array(sha256(tmp_path / "t.npz")))
    row, = X.residuals(folder, tmp_path / "p.npz", tmp_path / "t.npz")["rows"]
    shares = [row[n]["share_of_test_errors_smaller"] for n in E.TARGETS]
    assert shares[0] < 0.02 and 0.6 < shares[1] < 0.76 and shares[2] == 1.0
    assert row["ln1p_tc_ad_mu010"]["calculated_minus_predicted"] == pytest.approx(5.0, abs=1e-3)
    (folder / "residuals.json").unlink()
    np.savez(tmp_path / "q.npz", **{**made, "ids": np.array(["other"])}, test_predictions_sha256=np.array(sha256(tmp_path / "t.npz")))
    with pytest.raises(SystemExit, match="was not made from"):
        X.residuals(folder, tmp_path / "q.npz", tmp_path / "t.npz")
    np.savez(tmp_path / "old.npz", **made)                       # predictions that do not say which run made them
    for predictions, test_rows in (("p.npz", "u.npz"), ("old.npz", "t.npz")):                     # u: another run's test rows
        with pytest.raises(SystemExit, match="is not the test_predictions.npz of the run that made"):
            X.residuals(folder, tmp_path / predictions, tmp_path / test_rows)
    assert not (folder / "residuals.json").exists()
