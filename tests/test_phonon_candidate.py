"""The Hazel candidate packages: input generation, relaxed-cell parsing and the chain report."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import phonon_chain_report as R  # noqa: E402
import prepare_phonon_candidate as P  # noqa: E402

RELAX = """
Begin final coordinates
     new unit-cell volume =    392.0 a.u.^3
CELL_PARAMETERS (angstrom)
   3.880000000   0.000000000   0.000000000
   0.000000000   3.880000000   0.000000000
   0.000000000   0.000000000   3.880000000

ATOMIC_POSITIONS (crystal)
Ir            0.0000000000        0.0000000000        0.0000000000
Re            0.0000000000        0.5000000000        0.5000000000
Re            0.5000000000        0.0000000000        0.5000000000
Re            0.5000000000        0.5000000000        0.0000000000
End final coordinates
"""


def test_from_relax_reads_the_final_cell_and_positions():
    cell, sites = P.from_relax(RELAX)
    assert cell[0] == [3.88, 0.0, 0.0] and len(sites) == 4
    assert sites[1] == ("Re", [0.0, 0.5, 0.5])
    with pytest.raises(SystemExit):
        P.from_relax("the run stopped early")


def test_from_relax_converts_alat_units():
    text = RELAX.replace("(angstrom)", "(alat= 7.33213700)").replace("3.880000000", "1.000000000")
    cell, _ = P.from_relax(text)
    assert abs(cell[0][0] - 7.332137 * P.BOHR) < 1e-9


def test_meshes_are_consistent_for_every_candidate():
    for spec in P.CANDIDATES.values():
        for k, q in ((spec["k"], spec["q"]), (spec["smoke_k"], spec["smoke_q"])):
            assert all(a % b == 0 for a, b in zip(k, q))          # q must divide k for the interpolation


def test_inputs_carry_the_settings_the_method_needs():
    pytest.importorskip("pymatgen")
    cell, sites = P.from_relax(RELAX)
    scf = P.pw_input("re3ir", "scf", cell, sites, (12, 12, 12), la2f=True)
    assert "la2F        = .true." in scf and " 12 12 12 0 0 0" in scf and "nat         = 4" in scf
    assert "Re_ONCV_PBE_sr.upf" in scf and "Ir_ONCV_PBE_sr.upf" in scf and "pseudo_dir  = '../pp/'" in scf
    ph = P.ph_input("re3ir", (4, 4, 4))
    assert "electron_phonon = 'interpolated'" in ph and "recover  = .true." in ph and "nq1 = 4" in ph
    assert "la2F   = .true." in P.q2r_input("re3ir") and "la2F   = .true." in P.matdyn_input("re3ir", (24, 24, 24))


def test_allen_dynes_matches_a_hand_calculation():
    assert abs(R.allen_dynes(1.0, 100.0, 0.10) - 6.96) < 0.02
    assert R.allen_dynes(0.1, 100.0, 0.13) == 0.0                 # too weak to superconduct


def test_report_reads_frequencies_and_flags_imaginary_modes(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    (tmp_path / "package.json").write_text('{"name": "x", "formula": "X"}', encoding="utf-8")
    (tmp_path / "CHAIN_MODE.txt").write_text("mode=full\n", encoding="utf-8")
    (run / "x.dyn0").write_text("", encoding="utf-8")
    (run / "x.dyn1").write_text("     freq (    1) =      -1.50 [THz] =     -50.03 [cm-1]\n"
                                "     freq (    2) =       3.00 [THz] =     100.07 [cm-1]\n", encoding="utf-8")
    out = R.report(run)
    assert out["lowest_frequency_cm1"] == -50.03 and out["imaginary_mode"] is True
    assert out["verdict"].startswith("incomplete") or out["verdict"].startswith("fails")


def test_symmetrise_restores_the_symmetry_rounding_lost():
    """Zr6Ga2Ni's Materials Project coordinates, as stored: 2 operations before, the 12 of P-62m after."""
    pytest.importorskip("pymatgen")
    from pymatgen.core import Lattice, Structure
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    cell = [[3.90878567, -6.77034521, -0.00000008], [3.90883824, 6.77037573, 0.00000004], [-0.00000002, 0.00000003, 3.3873679]]
    sites = [("Zr", [0.25264019, 0.99999461, 0.50000002]), ("Zr", [0.99999866, 0.25264437, 0.50000003]),
             ("Zr", [0.74735709, 0.74735842, 0.50000002]), ("Zr", [0.59502954, 0.99998575, 0.99999997]),
             ("Zr", [0.9999927, 0.5950267, 0.99999997]), ("Zr", [0.40495731, 0.40495211, 0.0]),
             ("Ga", [0.33331795, 0.66666693, 0.49999999]), ("Ga", [0.66668244, 0.33333046, 0.5]),
             ("Ni", [0.00002413, 0.00004066, 0.00000001])]

    def operations(c, s):
        structure = Structure(Lattice(c), [e for e, _ in s], [x for _, x in s])
        return len(SpacegroupAnalyzer(structure, symprec=1e-5).get_symmetry_operations())

    assert operations(cell, sites) == 2
    new_cell, new_sites = P.symmetrise(cell, sites)
    assert operations(new_cell, new_sites) == 12
    assert sorted(e for e, _ in new_sites) == sorted(e for e, _ in sites)


LAMBDA_FILE = """
  Electron-phonon coupling constant, lambda

 Broadening   0.0150 lambda       2.8010 dos(Ef) 24.8488 omega_ln [K]     79.7752
 Broadening   0.0200 lambda       2.6031 dos(Ef) 23.5174 omega_ln [K]     80.6585
 Broadening   0.0250 lambda       2.4204 dos(Ef) 22.8094 omega_ln [K]     81.6900
"""


def test_lambda_table_reads_matdyn_s_real_format():
    """Lines copied from the lambda file matdyn.x 7.6 wrote in the Re3Ir rehearsal."""
    rows = R.lambda_table(LAMBDA_FILE)
    assert [row["broadening_ry"] for row in rows] == [0.015, 0.02, 0.025]
    assert rows[1] == {"broadening_ry": 0.02, "lambda": 2.6031, "dos_ef": 23.5174, "omega_log_k": 80.6585}


def test_report_finds_the_package_when_given_a_relative_path(tmp_path, monkeypatch):
    """The job runs the report as `phonon_chain_report.py .` from inside run/; it must still read ../package.json."""
    run = tmp_path / "run"
    run.mkdir()
    (tmp_path / "package.json").write_text('{"name": "x", "formula": "X"}', encoding="utf-8")
    (tmp_path / "CHAIN_MODE.txt").write_text("mode=smoke\n", encoding="utf-8")
    (run / "x.dyn0").write_text("", encoding="utf-8")
    (run / "x.dyn1").write_text("     freq (    1) =       3.00 [THz] =     100.07 [cm-1]\n", encoding="utf-8")
    (run / "lambda").write_text(LAMBDA_FILE, encoding="utf-8")
    monkeypatch.chdir(run)
    out = R.report(Path("."))
    assert out["formula"] == "X" and out["mode"] == "smoke"
    assert out["verdict"].startswith("smoke run") and out["headline"]["lambda"] == 2.6031


def test_hexagonal_cells_are_written_in_quantum_espresso_s_setting():
    """SbTe2's relaxed cell as the Materials Project orients it; ph.x refused to label its modes in that setting."""
    cell = P.qe_orientation([[2.218996908, -3.843414532, 0.0], [2.218996908, 3.843414532, 0.0], [0.0, 0.0, 5.687223496]])
    a = (2.218996908 ** 2 + 3.843414532 ** 2) ** 0.5
    assert cell[0] == [pytest.approx(a), 0.0, 0.0]
    assert cell[1] == [pytest.approx(-a / 2), pytest.approx(a * 3 ** 0.5 / 2), 0.0]
    assert cell[2] == [0.0, 0.0, pytest.approx(5.687223496)]
    cubic = [[3.88, 0.0, 0.0], [0.0, 3.88, 0.0], [0.0, 0.0, 3.88]]
    assert P.qe_orientation(cubic) == cubic


GAMMA_DYN = """
     Diagonalizing the dynamical matrix

     q = (    0.000000000   0.000000000   0.000000000 )

 **************************************************************************
     freq (    1) =      -0.320745 [THz] =     -10.698889 [cm-1]
 (  0.574290  0.000000 -0.000025  0.000000  0.000000  0.000000 )
 (  0.578874  0.000000 -0.000025  0.000000  0.000000  0.000000 )
 (  0.578874  0.000000 -0.000025  0.000000  0.000000  0.000000 )
     freq (    2) =       2.217168 [THz] =      73.956764 [cm-1]
 (  0.000000  0.000000  0.000000  0.000000  0.000000  0.000000 )
 (  0.707107  0.000000  0.000000  0.000000  0.000000  0.000000 )
 ( -0.707107  0.000000  0.000000  0.000000  0.000000  0.000000 )
 **************************************************************************
"""


def test_zone_centre_translations_are_not_counted_as_imaginary_modes():
    """Lines from SbTe2's zone-centre file: the -10.7 cm-1 mode is the whole crystal sliding, zero by symmetry."""
    found = R.modes(GAMMA_DYN)
    assert [item["translation"] for item in found] == [True, False]
    assert R.frequencies(GAMMA_DYN) == [73.956764]


def test_the_same_pattern_away_from_the_zone_centre_still_counts():
    """A soft mode is only excused at q = 0. Anywhere else, atoms moving together is a real (acoustic) mode."""
    elsewhere = GAMMA_DYN.replace("0.000000000   0.000000000   0.000000000 )", "0.000000000   0.000000000   0.500000000 )")
    assert R.frequencies(elsewhere) == [-10.698889, 73.956764]


def test_a_soft_optical_mode_at_the_zone_centre_still_counts():
    soft = GAMMA_DYN.replace("2.217168 [THz] =      73.956764", "-1.169600 [THz] =     -39.013358")
    assert R.frequencies(soft) == [-39.013358]


@pytest.mark.parametrize("name", ["re3ir", "srauh3"])
def test_a_full_run_of_a_candidate_that_failed_its_pre_check_is_refused(tmp_path, name):
    import subprocess

    script = ROOT / "scripts/hpc/submit_phonon_chain.sh"
    package = ROOT / "data/benchmarks/candidates" / name
    assert (package / "PRECHECK_FAILED.txt").is_file()

    def run(**extra):
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", **extra}
        return subprocess.run([str(script), str(package), str(tmp_path / "run"), "compute", "normal", "4"],
                              env=env, capture_output=True, text=True)

    refused = run(CHAIN_MODE="full")
    assert refused.returncode == 6 and "failed its stability pre-check" in refused.stderr
    assert run(CHAIN_MODE="full", ALLOW_FAILED="1").returncode == 0
    assert run(CHAIN_MODE="smoke").returncode == 0


def _dry_run_of_the_chain(tmp_path, **extra):
    import subprocess

    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", **extra}
    return subprocess.run([str(ROOT / "scripts/hpc/submit_phonon_chain.sh"), str(ROOT / "data/benchmarks/candidates/sbte2"),
                           str(tmp_path / "run"), "compute", "normal", "16"], env=env, capture_output=True, text=True)


def test_every_job_gets_one_openmp_thread_per_rank_unless_told_otherwise(tmp_path):
    plain = _dry_run_of_the_chain(tmp_path)
    assert plain.returncode == 0
    assert plain.stderr.count("--export=ALL,OMP_NUM_THREADS=1") == 6
    assert _dry_run_of_the_chain(tmp_path / "b", OMP_THREADS="2").stderr.count("--export=ALL,OMP_NUM_THREADS=2") == 6
    # A thread count left in the shell by a site module is not passed on to the jobs.
    shell = _dry_run_of_the_chain(tmp_path / "c", OMP_NUM_THREADS="16")
    assert "OMP_NUM_THREADS=16" not in shell.stderr and shell.stderr.count("--export=ALL,OMP_NUM_THREADS=1") == 6
    # 08 and 010 would be read as octal by bash arithmetic, 00 is not a positive count, and a
    # huge value has no use; each is refused instead of being passed on or dropped silently.
    for i, bad in enumerate(("0", "00", "08", "010", "two", "-1", "1 2", "99999999999999999999")):
        refused = _dry_run_of_the_chain(tmp_path / f"d{i}", OMP_THREADS=bad)
        assert refused.returncode == 2 and "OMP_THREADS" in refused.stderr, bad
    assert _dry_run_of_the_chain(tmp_path / "e", OMP_THREADS="").stderr.count("OMP_NUM_THREADS=1") == 6  # empty = unset


def test_pools_apply_to_pw_and_ph_only_and_must_divide_the_tasks(tmp_path):
    plain = _dry_run_of_the_chain(tmp_path)
    assert plain.returncode == 0 and "-nk" not in plain.stderr
    pooled = _dry_run_of_the_chain(tmp_path / "b", NK="4")
    assert pooled.returncode == 0
    assert pooled.stderr.count("pw.x -nk 4 -in") == 2 and pooled.stderr.count("ph.x -nk 4 -in") == 1
    assert pooled.stderr.count("-nk") == 3  # q2r.x, matdyn.x and the report take no pools
    assert "mpirun -np 8 pw.x -nk 2 -in" in _dry_run_of_the_chain(tmp_path / "c", NK="2", LAUNCHER="mpirun -np 8").stderr
    # 18446744073709551618 is 2**64 + 2: bash arithmetic wraps it to 2, which divides 16, so only the
    # length guard stops it. (99999999999999999999 is refused by the divisibility test alone.)
    for i, bad in enumerate(("5", "0", "00", "08", "010", "x", "32", "99999999999999999999", "18446744073709551618")):
        refused = _dry_run_of_the_chain(tmp_path / f"d{i}", NK=bad)
        assert refused.returncode == 2 and "NK" in refused.stderr, bad


def test_the_task_count_is_checked_like_the_other_numbers(tmp_path):
    import subprocess

    script = ROOT / "scripts/hpc/submit_phonon_chain.sh"
    package = ROOT / "data/benchmarks/candidates/sbte2"

    def run(ntasks, **extra):
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", **extra}
        return subprocess.run([str(script), str(package), str(tmp_path / "run"), "compute", "normal", ntasks],
                              env=env, capture_output=True, text=True)

    for good in ("1", "4", "16", "128"):
        assert run(good).returncode == 0 and f"--ntasks={good}" in run(good).stderr, good
    # With NK set, 08 used to be dropped by bash arithmetic and the pool flag with it, and 010 passed as 8.
    for bad in ("0", "00", "08", "010", "-4", "x", "4 4", "99999999999999999999"):
        refused = run(bad, NK="2")
        assert refused.returncode == 2 and "ntasks" in refused.stderr, bad
        assert run(bad).returncode == 2, bad


def test_a_local_run_also_pins_the_thread_count(tmp_path):
    import subprocess

    # Stand-ins for the QE programs print the thread count they inherit, and a stand-in mpirun
    # drops its own arguments, so the real LOCAL branch runs end to end without QE or MPI.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("pw.x", "ph.x", "q2r.x", "matdyn.x"):
        (bin_dir / name).write_text('#!/bin/sh\necho "threads=$OMP_NUM_THREADS"\n')
        (bin_dir / name).chmod(0o755)
    (bin_dir / "mpirun").write_text('#!/bin/sh\nshift 2\nexec "$@"\n')
    (bin_dir / "mpirun").chmod(0o755)

    def run(name, **extra):
        env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"), "LOCAL": "1", **extra}
        out = tmp_path / name
        done = subprocess.run([str(ROOT / "scripts/hpc/submit_phonon_chain.sh"), str(ROOT / "data/benchmarks/candidates/sbte2"),
                               str(out), "compute", "normal", "4"], env=env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return {f: (out / "run" / f).read_text().strip() for f in ("scf_fit.out", "scf.out", "ph.out", "q2r.out", "matdyn.out")}

    # A thread count left in the shell by a site module does not reach the programs ...
    assert set(run("a", OMP_NUM_THREADS="16").values()) == {"threads=1"}
    # ... and OMP_THREADS reaches all of them.
    assert set(run("b", OMP_THREADS="2", OMP_NUM_THREADS="16").values()) == {"threads=2"}


def test_memory_is_requested_only_when_asked(tmp_path):
    import subprocess

    script = ROOT / "scripts/hpc/submit_phonon_chain.sh"
    package = ROOT / "data/benchmarks/candidates/sbte2"

    def run(**extra):
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", **extra}
        return subprocess.run([str(script), str(package), str(tmp_path / "run"), "compute_partners", "short", "16"],
                              env=env, capture_output=True, text=True)

    plain, asked = run(), run(MEM="16G")
    assert plain.returncode == 0 and "--mem" not in plain.stderr
    assert asked.returncode == 0 and asked.stderr.count("--mem=16G") == 6
    assert "--partition=compute_partners --qos=short" in asked.stderr


def test_a_node_feature_is_required_only_when_asked(tmp_path):
    """CONSTRAINT=<feature> holds every job of the chain to nodes with that feature; unset, nothing is added."""
    import subprocess

    script = ROOT / "scripts/hpc/submit_phonon_chain.sh"
    package = ROOT / "data/benchmarks/candidates/sbte2"

    def run(**extra):
        env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", **extra}
        return subprocess.run([str(script), str(package), str(tmp_path / "run"), "compute", "normal", "16"],
                              env=env, capture_output=True, text=True)

    plain, empty, asked = run(), run(CONSTRAINT=""), run(CONSTRAINT="cascadelake")
    assert plain.returncode == 0 and "--constraint" not in plain.stderr
    assert empty.returncode == 0 and "--constraint" not in empty.stderr
    assert asked.returncode == 0 and asked.stderr.count("--constraint=cascadelake") == 6
    lines = [line for line in asked.stderr.splitlines() if line.startswith("sbatch ")]
    assert len(lines) == 6 and all(line.count("--constraint=") == 1 and "--wrap=" in line for line in lines)


PHONON_FIXTURES = ROOT / "tests/fixtures/phonon"


@pytest.mark.parametrize("name, translations, lowest_real, counted", [
    ("namgpb2", [18.054071, 18.054071, 18.054071], 60.435167, 9),
    ("limgpb2", [14.66871, 14.66871, 14.66871], 72.305195, 9),
    ("csir2p2", [-9.37198, 11.880014, 11.880014], 50.831082, 12),
])
def test_translations_are_found_when_atoms_differ_in_mass(name, translations, lowest_real, counted):
    """Real zone-centre files from the shortlist 2 pre-check. Na and Pb move by different amounts in a translation
    that ph.x has left impure, so the equal-amounts test missed them; the mass-weighted overlap does not."""
    text = (PHONON_FIXTURES / f"{name}.gamma.dyn").read_text(encoding="utf-8")
    found = R.modes(text)
    assert [item["cm1"] for item in found if item["translation"]] == translations
    values = R.frequencies(text)
    assert len(values) == counted and min(values) == lowest_real


def test_masses_are_read_from_the_header_in_atom_order():
    text = (PHONON_FIXTURES / "namgpb2.gamma.dyn").read_text(encoding="utf-8")
    masses = R.atom_masses(text)
    assert len(masses) == 4 and masses[2] == masses[3]                 # Na, Mg, Pb, Pb
    assert masses[2] / masses[0] == pytest.approx(207.2 / 22.99, rel=1e-3)
    assert R.atom_masses(GAMMA_DYN) is None                            # no header: the older test is used


def test_a_soft_optical_mode_still_counts_with_unequal_masses():
    text = (PHONON_FIXTURES / "namgpb2.gamma.dyn").read_text(encoding="utf-8")
    soft = text.replace("1.811801 [THz] =      60.435167", "-1.199170 [THz] =     -40.000000")
    assert soft != text and min(R.frequencies(soft)) == -40.0


def test_translations_are_excused_only_at_the_zone_centre_with_unequal_masses():
    text = (PHONON_FIXTURES / "csir2p2.gamma.dyn").read_text(encoding="utf-8")
    moved = text.replace("q = (    0.000000000   0.000000000   0.000000000 )",
                         "q = (    0.000000000   0.000000000   0.500000000 )")
    assert moved != text and min(R.frequencies(moved)) == -9.37198


def test_the_modes_of_a_one_atom_cell_at_the_zone_centre_are_translations():
    """Aluminium's zone-centre file from the split-and-join test of 2026-12-11 (docs/hazel-candidates.md). Its three
    modes are the crystal sliding as a whole; until 2026-12-12 they were counted as ordinary modes (F35)."""
    text = (PHONON_FIXTURES / "al.gamma.dyn").read_text(encoding="utf-8")
    assert R.atom_masses(text) == [pytest.approx(24590.765679071552)]
    found = R.modes(text)
    assert [item["cm1"] for item in found] == [1.748443] * 3 and all(item["translation"] for item in found)
    assert R.frequencies(text) == []
    sunk = text.replace("0.052417 [THz] =       1.748443", "-0.269813 [THz] =      -9.000000")
    assert sunk != text and R.frequencies(sunk) == []                  # below -5 cm-1, and still not a mode


def test_a_one_atom_cell_away_from_the_zone_centre_has_three_modes_that_count():
    text = (PHONON_FIXTURES / "al.gamma.dyn").read_text(encoding="utf-8")
    moved = text.replace("q = (    0.000000000   0.000000000   0.000000000 )",
                         "q = (    0.000000000   0.000000000   0.500000000 )")
    assert moved != text and R.frequencies(moved) == [1.748443] * 3


def test_a_single_vector_without_a_header_is_not_excused():
    """No header means no atom count, so one vector per mode could be a file cut short."""
    text = (PHONON_FIXTURES / "al.gamma.dyn").read_text(encoding="utf-8")
    body = text[text.index("     Diagonalizing the dynamical matrix"):]
    assert R.atom_masses(body) is None and R.frequencies(body) == [1.748443] * 3


def test_the_overlap_is_one_for_a_pure_translation_and_zero_for_no_net_momentum():
    masses = [1.0, 9.0]
    assert R.translation_overlap([(0.3, 0.0, 0.0), (0.3, 0.0, 0.0)], masses) == pytest.approx(1.0)
    assert R.translation_overlap([(0.9, 0.0, 0.0), (-0.1, 0.0, 0.0)], masses) == pytest.approx(0.0)
    # the light atom moving alone is mostly not a translation
    assert R.translation_overlap([(1.0, 0.0, 0.0), (0.0, 0.0, 0.0)], masses) < 0.4


def qe_output(program: str, version: str = "7.6", processes: int = 16, done: bool = True) -> str:
    lines = [f"     Program {program} v.{version} starts on 17Nov2026 at 17: 6:45 ",
             f"     Parallel version (MPI & OpenMP), running on      {processes} processor cores"]
    if processes > 1:
        lines.append(f"     Number of MPI processes:                {processes}")
    lines.append("   JOB DONE." if done else "     iter #   5 total cpu time :  5077.4 secs")
    return "\n".join(lines) + "\n"


def chain_outputs(run, **changes):
    names = {"scf_fit.out": "PWSCF", "scf.out": "PWSCF", "ph.out": "PHONON", "q2r.out": "Q2R", "matdyn.out": "MATDYN"}
    for name, program in names.items():
        options = {"processes": 16 if program in ("PWSCF", "PHONON") else 1, **changes.get(name, {})}
        if options.pop("missing", False):
            continue
        (run / name).write_text(qe_output(program, **options), encoding="utf-8")


def test_the_report_records_which_quantum_espresso_ran(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    chain_outputs(run)
    out = R.programs(run)
    assert out["is_quantum_espresso"] and out["versions"] == ["7.6"] and out["matches_validated_version"]
    assert out["all_finished"]
    assert out["outputs"]["ph.out"] == {"present": True, "program": "PHONON", "version": "7.6", "mpi_processes": 16,
                                        "finished": True}
    assert out["outputs"]["q2r.out"]["mpi_processes"] == 1


def test_the_report_flags_another_version_an_unfinished_step_and_a_serial_run(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    chain_outputs(run, **{"ph.out": {"version": "7.3.1", "processes": 1, "done": False}, "matdyn.out": {"missing": True}})
    out = R.programs(run)
    assert out["versions"] == ["7.3.1", "7.6"] and not out["matches_validated_version"]
    assert not out["all_finished"] and out["outputs"]["matdyn.out"] == {"present": False}
    assert out["outputs"]["ph.out"]["mpi_processes"] == 1 and out["outputs"]["ph.out"]["finished"] is False


def test_a_file_that_is_not_quantum_espresso_output_is_caught(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    chain_outputs(run)
    (run / "scf.out").write_text("slurmstepd: error: execve(): pw.x: No such file or directory\n", encoding="utf-8")
    out = R.programs(run)
    assert not out["is_quantum_espresso"] and out["outputs"]["scf.out"]["program"] is None


def test_every_candidate_names_exactly_one_structure_source():
    for name, spec in P.CANDIDATES.items():
        sources = [key for key in ("mp_id", "alexandria_id") if key in spec]
        assert len(sources) == 1, name
        if "alexandria_id" in spec:
            assert spec["alexandria_id"] in P.ALEXANDRIA, name
        assert P.source_fields(spec) == {sources[0]: spec[sources[0]]}


def test_the_tetragonal_namgpb2_starts_from_alexandria_s_layered_structure():
    spec = P.CANDIDATES["namgpb2tet"]
    cell, sites = P.initial_structure(spec)
    assert sorted(element for element, _ in sites) == ["Mg", "Na", "Pb", "Pb"]
    assert abs(cell[0][0] - cell[1][1]) < 1e-9 and cell[2][2] > 2 * cell[0][0]   # tetragonal, c about 2a
    # Pb on the cell edge at heights z and 1 - z; Na and Mg at the face centre, stacked along c.
    lead = sorted(xyz[2] for element, xyz in sites if element == "Pb")
    assert abs(lead[0] + lead[1] - 1.0) < 1e-9
    assert {element: xyz for element, xyz in sites if element != "Pb"} == {"Na": [0.5, 0.5, 0.5], "Mg": [0.5, 0.5, 0.0]}


def test_the_tetragonal_namgpb2_keeps_its_symmetry_when_symmetrised():
    pytest.importorskip("pymatgen")
    from pymatgen.core import Lattice, Structure
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    cell, sites = P.symmetrise(*P.initial_structure(P.CANDIDATES["namgpb2tet"]))
    structure = Structure(Lattice(cell), [s for s, _ in sites], [xyz for _, xyz in sites])
    assert SpacegroupAnalyzer(structure, symprec=1e-3).get_space_group_symbol() == "P4/mmm"


# la2F: only the fit run may set it (docs/hazel-candidates.md, correction of 2026-11-29). pw.x writes
# <prefix>.a2Fsave whenever la2F is set, so a coarse scf.in with it overwrites the fit mesh's file, and ph.x
# then takes the coupling from the coarse mesh without any error.
LA2F = "    la2F        = .true."
PACKAGES = sorted(p for p in (ROOT / "data/benchmarks/candidates").iterdir() if (p / "chain.conf").is_file())


def test_every_package_sets_la2f_in_the_fit_run_only():
    assert len(PACKAGES) >= 14
    for package in PACKAGES:
        assert LA2F in (package / "run/scf_fit.in").read_text(encoding="utf-8"), package.name
        assert "la2f" not in (package / "run/scf.in").read_text(encoding="utf-8").lower(), package.name


def test_the_generator_sets_la2f_in_the_fit_run_only(tmp_path, monkeypatch):
    pytest.importorskip("pymatgen")
    relax = tmp_path / "relax.out"
    relax.write_text(RELAX, encoding="utf-8")
    monkeypatch.setattr(P, "OUT", tmp_path / "out")
    P.cmd_package("re3ir", relax)
    run = tmp_path / "out/re3ir/run"
    assert LA2F in (run / "scf_fit.in").read_text(encoding="utf-8")
    assert "la2F" not in (run / "scf.in").read_text(encoding="utf-8")


def test_the_generator_writes_larger_time_limits_only_where_set(tmp_path, monkeypatch):
    pytest.importorskip("pymatgen")
    relax = tmp_path / "relax.out"
    relax.write_text(RELAX, encoding="utf-8")
    monkeypatch.setattr(P, "OUT", tmp_path / "out")
    monkeypatch.setitem(P.CANDIDATES, "re3ir", {**P.CANDIDATES["re3ir"], "fit_time": "06:00:00"})
    P.cmd_package("re3ir", relax)
    conf = (tmp_path / "out/re3ir/chain.conf").read_text(encoding="utf-8")
    assert "FIT_TIME=06:00:00" in conf and "SMOKE_PH_TIME" not in conf and "SCF_TIME" not in conf


def _chain(tmp_path, package, mode="full", **extra):
    import subprocess

    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), "DRY_RUN": "1", "CHAIN_MODE": mode, **extra}
    return subprocess.run([str(ROOT / "scripts/hpc/submit_phonon_chain.sh"), str(package), str(tmp_path / "run"),
                           "compute", "normal", "16"], env=env, capture_output=True, text=True)


def test_the_chain_refuses_a_package_whose_coarse_scf_sets_la2f(tmp_path):
    import shutil

    package = tmp_path / "pkg"
    shutil.copytree(ROOT / "data/benchmarks/candidates/sbte2", package)
    scf = package / "run/scf.in"
    scf.write_text(scf.read_text(encoding="utf-8").replace("    degauss", "    la2F = .TRUE.\n    degauss"), encoding="utf-8")
    for mode in ("full", "smoke"):
        refused = _chain(tmp_path, package, mode)
        assert refused.returncode == 7 and "scf.in sets la2F" in refused.stderr
    fit = package / "run/scf_fit.in"
    scf.write_text((ROOT / "data/benchmarks/candidates/sbte2/run/scf.in").read_text(encoding="utf-8"), encoding="utf-8")
    fit.write_text(fit.read_text(encoding="utf-8").replace(LA2F + "\n", ""), encoding="utf-8")
    refused = _chain(tmp_path, package)
    assert refused.returncode == 7 and "scf_fit.in must set la2F" in refused.stderr


def test_the_chain_reads_larger_time_limits_from_chain_conf(tmp_path):
    full = _chain(tmp_path, ROOT / "data/benchmarks/candidates/li2ta3n5")
    assert full.returncode == 0
    assert "rtsc-li2ta3n5-scf-fit --time=06:00:00" in full.stderr.replace("--partition=compute --qos=normal --nodes=1 --ntasks=16 ", "")
    assert "--time=96:00:00" in full.stderr and "--time=01:00:00" in full.stderr
    smoke = _chain(tmp_path, ROOT / "data/benchmarks/candidates/li2ta3n5", "smoke")
    assert smoke.returncode == 0 and "--time=08:00:00" in smoke.stderr
    assert "--time=12:00:00" in _chain(tmp_path, ROOT / "data/benchmarks/candidates/li2ta3n5", PH_TIME="12:00:00").stderr
    plain = _chain(tmp_path, ROOT / "data/benchmarks/candidates/sbte2")
    default_ph = [line.split("=")[1] for line in (ROOT / "data/benchmarks/candidates/sbte2/chain.conf").read_text().splitlines()
                  if line.startswith("FULL_PH_TIME=")][0]
    assert plain.returncode == 0 and plain.stderr.count("--time=01:50:00") == 1 and f"--time={default_ph}" in plain.stderr
    assert _chain(tmp_path, ROOT / "data/benchmarks/candidates/sbte2", "smoke").stderr.count("--time=01:50:00") == 2


def _a2fsave(nbnd, nks, mesh, wrap=4, repeat=False):
    values = [f"{0.1 * i:.6f}" for i in range(nbnd * nks)] + ["0.0"] * (3 * nks) + [f"{2.0 / nks:.6f}"] * nks
    if repeat:                                   # Intel Fortran writes repeated values as a count, e.g. 3*0.0
        values = values[:nbnd * nks] + [f"{3 * nks}*0.0"] + values[nbnd * nks + 3 * nks:]
    lines = [f"{nbnd:12d}{nks:12d}"] + [" ".join(values[i:i + wrap]) for i in range(0, len(values), wrap)]
    return "\n".join(lines + ["".join(f"{m:12d}" for m in mesh), "  8", "  1 0 0 0 1 0 0 0 1"]) + "\n"


@pytest.mark.parametrize("wrap, repeat", [(10**6, False), (4, False), (3, True)])
def test_the_a2fsave_mesh_is_read_however_the_lines_wrap(tmp_path, wrap, repeat):
    path = tmp_path / "x.a2Fsave"
    path.write_text(_a2fsave(5, 7, (6, 6, 4), wrap, repeat), encoding="utf-8")
    assert R.a2fsave_mesh(path) == [6, 6, 4]
    assert R.a2fsave_mesh(tmp_path / "missing") is None


def _full_run(tmp_path, saved_mesh):
    run = tmp_path / "run"
    (run / "tmp").mkdir(parents=True)
    (tmp_path / "package.json").write_text('{"name": "x", "formula": "X"}', encoding="utf-8")
    (tmp_path / "CHAIN_MODE.txt").write_text("mode=full\n", encoding="utf-8")
    (run / "x.dyn0").write_text("", encoding="utf-8")
    (run / "x.dyn1").write_text("     freq (    1) =       3.00 [THz] =     100.07 [cm-1]\n", encoding="utf-8")
    (run / "lambda").write_text(LAMBDA_FILE, encoding="utf-8")
    (run / "scf_fit.in").write_text("K_POINTS automatic\n 12 12 8 0 0 0\n", encoding="utf-8")
    (run / "tmp/x.a2Fsave").write_text(_a2fsave(5, 7, saved_mesh), encoding="utf-8")
    return R.report(run)


def test_a_report_whose_coupling_used_the_coarse_mesh_is_marked_invalid(tmp_path):
    out = _full_run(tmp_path, (6, 6, 4))
    assert out["coupling_fit_mesh"] == {"a2fsave_mesh": [6, 6, 4], "scf_fit_mesh": [12, 12, 8], "matches": False}
    assert out["verdict"].startswith("invalid coupling")


def test_a_report_whose_coupling_used_the_fit_mesh_keeps_its_verdict(tmp_path):
    out = _full_run(tmp_path, (12, 12, 8))
    assert out["coupling_fit_mesh"]["matches"] is True and out["verdict"].startswith("passes")


def test_a_real_a2fsave_from_quantum_espresso_7_6_is_read():
    """The LiGaIr smoke rehearsal's file, written by the coarse run before the fix: 40 bands, 21 k-points, 6x6x4."""
    path = PHONON_FIXTURES / "ligair-smoke-coarse.a2Fsave"
    assert R.a2fsave_mesh(path) == [6, 6, 4]
    tokens = R.fortran_tokens(path.read_text(encoding="utf-8"))
    weights = [float(t) for t in tokens[2 + 40 * 21 + 3 * 21: 2 + 40 * 21 + 4 * 21]]
    assert abs(sum(weights) - 2.0) < 1e-6                     # the parser lands on the weights, then the mesh


def test_a_cut_short_a2fsave_gives_no_mesh(tmp_path):
    text = (PHONON_FIXTURES / "ligair-smoke-coarse.a2Fsave").read_text(encoding="utf-8")
    cut = text[:text.rindex("6           6           4")] + "6           6"
    (tmp_path / "x.a2Fsave").write_text(cut, encoding="utf-8")
    assert R.a2fsave_mesh(tmp_path / "x.a2Fsave") is None


@pytest.mark.parametrize("card", ["K_POINTS automatic", "K_POINTS {automatic}", "K_POINTS (automatic)",
                                  "k_points AUTOMATIC", "K_POINTS { automatic }", "K_POINTS automatic ! dense"])
def test_the_input_mesh_is_read_in_every_spelling_pw_x_accepts(tmp_path, card):
    path = tmp_path / "scf_fit.in"
    path.write_text(f"! K_POINTS automatic\n! 2 2 2 0 0 0\n{card}\n 12 12 8 1 1 1\n", encoding="utf-8")
    assert R.input_mesh(path) == [12, 12, 8]


def test_a_full_run_whose_a2fsave_is_gone_is_marked_unverified(tmp_path):
    out = _full_run(tmp_path, (12, 12, 8))
    (tmp_path / "run/tmp/x.a2Fsave").unlink()
    out = R.report(tmp_path / "run")
    assert out["coupling_fit_mesh"]["matches"] is None and out["verdict"].startswith("coupling unverified")


@pytest.mark.parametrize("line", ["la2F = .t.", "la2F = T", "la2f = true", "LA2F=.TRUE", "la2F\t=\t.true.",
                                  "degauss = 0.02, la2F = .true."])
def test_the_chain_refuses_every_spelling_of_la2f_true_in_the_coarse_scf(tmp_path, line):
    import shutil

    package = tmp_path / "pkg"
    shutil.copytree(ROOT / "data/benchmarks/candidates/sbte2", package)
    scf = package / "run/scf.in"
    scf.write_text(scf.read_text(encoding="utf-8").replace(" &electrons", f"    {line}\n &electrons"), encoding="utf-8")
    refused = _chain(tmp_path, package)
    assert refused.returncode == 7 and "scf.in sets la2F" in refused.stderr


@pytest.mark.parametrize("line", ["! la2F = .true.", "la2F = .false.", "la2F = F"])
def test_the_chain_accepts_a_coarse_scf_that_leaves_la2f_off(tmp_path, line):
    import shutil

    package = tmp_path / "pkg"
    shutil.copytree(ROOT / "data/benchmarks/candidates/sbte2", package)
    shutil.copytree(ROOT / "data/benchmarks/candidates/pp", tmp_path / "pp")
    scf = package / "run/scf.in"
    scf.write_text(scf.read_text(encoding="utf-8").replace(" &electrons", f"    {line}\n &electrons"), encoding="utf-8")
    assert _chain(tmp_path, package).returncode == 0


def test_the_chain_checks_a_resumed_run_s_own_inputs_and_a2fsave(tmp_path):
    package = ROOT / "data/benchmarks/candidates/sbte2"
    assert _chain(tmp_path, package).returncode == 0                       # makes tmp_path/run as a fresh run
    run = tmp_path / "run/run"
    scf = run / "scf.in"
    fixed = scf.read_text(encoding="utf-8")
    scf.write_text(fixed.replace(" &electrons", LA2F + "\n &electrons"), encoding="utf-8")   # a pre-fix run folder
    resumed = _chain(tmp_path, package, START_AT="scf")
    assert resumed.returncode == 7 and "scf.in sets la2F" in resumed.stderr
    scf.write_text(fixed, encoding="utf-8")
    (run / "tmp").mkdir()
    (run / "tmp/sbte2.a2Fsave").write_text(_a2fsave(5, 7, (6, 6, 4)), encoding="utf-8")    # the coarse mesh
    resumed = _chain(tmp_path, package, START_AT="ph")
    assert resumed.returncode == 7 and "not the fit mesh" in resumed.stderr
    fit = R.input_mesh(run / "scf_fit.in")
    assert fit == [24, 24, 16]                                            # sbte2's full fit mesh
    (run / "tmp/sbte2.a2Fsave").write_text(_a2fsave(5, 7, fit), encoding="utf-8")
    assert _chain(tmp_path, package, START_AT="ph").returncode == 0


BENCHMARK = ROOT / "data/benchmarks/candidates/zr6ga2ni"       # the published benchmark, not a candidate


def _resumable(tmp_path):
    """A full-mode run folder of the benchmark whose a2Fsave holds its fit mesh, as after a finished fit step."""
    assert _chain(tmp_path, BENCHMARK).returncode == 0
    run = tmp_path / "run/run"
    (run / "tmp").mkdir()
    good = _a2fsave(5, 7, R.input_mesh(run / "scf_fit.in"))
    (run / "tmp/zr6ga2ni.a2Fsave").write_text(good, encoding="utf-8")
    return run, good


def _damage(run, good, damage):
    saved, fit = run / "tmp/zr6ga2ni.a2Fsave", run / "scf_fit.in"
    if damage in ("gone", "both"):
        saved.unlink()
    if damage == "garbage":
        saved.write_text("garbage\n", encoding="utf-8")
    if damage == "cut short":
        saved.write_text(good[:len(good) // 2], encoding="utf-8")
    if damage in ("no fit mesh", "both"):
        text = fit.read_text(encoding="utf-8")
        assert text.count("K_POINTS automatic") == 1
        fit.write_text(text.replace("K_POINTS automatic", "K_POINTS crystal"), encoding="utf-8")


UNREADABLE = ["gone", "garbage", "cut short", "no fit mesh", "both"]
RESUME_STEPS = ["scf", "ph", "q2r", "matdyn", "report"]


@pytest.mark.parametrize("start_at", RESUME_STEPS)
def test_a_resume_passes_when_the_a2fsave_holds_the_fit_mesh(tmp_path, start_at):
    _resumable(tmp_path)
    resumed = _chain(tmp_path, BENCHMARK, START_AT=start_at)
    assert resumed.returncode == 0 and f"rtsc-zr6ga2ni-{start_at}" in resumed.stderr


@pytest.mark.parametrize("damage", UNREADABLE)
@pytest.mark.parametrize("start_at", RESUME_STEPS)
def test_a_resume_is_refused_when_the_mesh_of_the_coupling_cannot_be_checked(tmp_path, start_at, damage):
    """Found on 2026-12-12: a resume at ph went through with an a2Fsave that held the word "garbage", because the
    chain refused only a mesh it could read and that was wrong (docs/hazel-candidates.md, "Found, not fixed")."""
    run, good = _resumable(tmp_path)
    _damage(run, good, damage)
    assert R.fit_mesh_check(run, "zr6ga2ni")["matches"] is None
    refused = _chain(tmp_path, BENCHMARK, START_AT=start_at)
    assert refused.returncode == 7 and "cannot check that tmp/zr6ga2ni.a2Fsave holds the fit mesh" in refused.stderr
    assert "sbatch" not in refused.stderr                                  # nothing would have been submitted
    named = {"gone": ["a2Fsave is missing"], "garbage": ["a2Fsave is missing"], "cut short": ["a2Fsave is missing"],
             "no fit mesh": ["scf_fit.in cannot be read"], "both": ["a2Fsave is missing", "scf_fit.in cannot be read"]}
    assert all(part in refused.stderr for part in named[damage])
    if damage == "no fit mesh":
        assert "a2Fsave is missing" not in refused.stderr                 # only what could not be read is named


@pytest.mark.parametrize("damage", UNREADABLE)
@pytest.mark.parametrize("start_at", RESUME_STEPS)
def test_allow_unverified_lets_the_steps_after_ph_run_and_nothing_else(tmp_path, start_at, damage):
    run, good = _resumable(tmp_path)
    _damage(run, good, damage)
    allowed = _chain(tmp_path, BENCHMARK, START_AT=start_at, ALLOW_UNVERIFIED="1")
    if start_at in ("scf", "ph"):                                         # ph.x reads the file: no way round
        assert allowed.returncode == 7 and "sbatch" not in allowed.stderr and "ph.x reads" in allowed.stderr
    else:
        assert allowed.returncode == 0 and "the report will call the coupling unverified" in allowed.stderr
        assert f"rtsc-zr6ga2ni-{start_at}" in allowed.stderr and "rtsc-zr6ga2ni-ph" not in allowed.stderr
    for not_one in ("0", "true", "yes", ""):                              # only ALLOW_UNVERIFIED=1 allows
        assert _chain(tmp_path, BENCHMARK, START_AT=start_at, ALLOW_UNVERIFIED=not_one).returncode == 7


@pytest.mark.parametrize("start_at", RESUME_STEPS)
def test_allow_unverified_does_not_excuse_an_a2fsave_on_the_wrong_mesh(tmp_path, start_at):
    run, _ = _resumable(tmp_path)
    (run / "tmp/zr6ga2ni.a2Fsave").write_text(_a2fsave(5, 7, R.input_mesh(run / "scf.in")), encoding="utf-8")
    for extra in ({}, {"ALLOW_UNVERIFIED": "1"}):
        refused = _chain(tmp_path, BENCHMARK, START_AT=start_at, **extra)
        assert refused.returncode == 7 and "not the fit mesh" in refused.stderr and "sbatch" not in refused.stderr


def test_a_fresh_start_does_not_look_for_an_a2fsave(tmp_path):
    """Nothing has run yet on a fresh start, so there is no file to check, with or without the switch."""
    assert _chain(tmp_path / "a", BENCHMARK).returncode == 0
    assert _chain(tmp_path / "b", BENCHMARK, ALLOW_UNVERIFIED="1").returncode == 0


@pytest.mark.parametrize("package", PACKAGES, ids=lambda p: p.name)
def test_the_fit_mesh_of_every_package_can_be_read_in_both_modes(tmp_path, package):
    """Otherwise the check above would refuse every resume of that package."""
    for mode in ("smoke", "full"):
        assert _chain(tmp_path / mode, package, mode, ALLOW_FAILED="1").returncode == 0
        assert R.input_mesh(tmp_path / mode / "run" / "run" / "scf_fit.in") is not None


def test_a_fresh_start_into_a_folder_with_an_earlier_run_is_refused(tmp_path):
    package = ROOT / "data/benchmarks/candidates/sbte2"
    assert _chain(tmp_path, package).returncode == 0
    (tmp_path / "run/run/tmp").mkdir()
    refused = _chain(tmp_path, package)
    assert refused.returncode == 8 and "already holds an earlier run" in refused.stderr


def test_time_limits_set_in_the_environment_win_over_chain_conf(tmp_path):
    out = _chain(tmp_path, ROOT / "data/benchmarks/candidates/li2ta3n5", FIT_TIME="01:55:00", PH_TIME="01:55:00")
    assert out.returncode == 0 and "--time=06:00:00" not in out.stderr and out.stderr.count("--time=01:55:00") == 2


@pytest.mark.parametrize("package", PACKAGES, ids=lambda p: p.name)
def test_every_package_passes_the_chain_s_checks_in_both_modes(tmp_path, package):
    for mode in ("smoke", "full"):
        out = _chain(tmp_path / mode, package, mode, ALLOW_FAILED="1")
        assert out.returncode == 0, (mode, out.stderr[-400:])
