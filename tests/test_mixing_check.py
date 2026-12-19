"""scripts/hpc/mixing_check.py: the reruns of the benchmark's q-points 3 and 6 under the default mixing, and rule 1.

Every test runs the script as the owner will, on folders laid out as on Hazel, with the benchmark's own inputs
(data/benchmarks/candidates/zr6ga2ni, the published benchmark, not a candidate) and with sbatch, scancel and
sacct replaced by stubs. The results (frequencies, lambda) are made up.
"""
import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import join_phonon_q_points as J  # noqa: E402
import phonon_chain_report as R  # noqa: E402
import test_compare_phonon_runs as TC  # noqa: E402
import test_join_phonon_q_points as TJ  # noqa: E402
import test_phonon_candidate as TP  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/mixing_check.py"
_spec = importlib.util.spec_from_file_location("mixing_check", SCRIPT)       # scripts/hpc is not put on sys.path
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)
PREFIX = "zr6ga2ni"
VECTORS = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.25), (0.0, 0.0, -0.5), (0.5, 0.0, 0.0), (0.5, 0.0, 0.25), (0.5, 0.0, -0.5)]
PIECES = {3: 18, 6: 27}
FREQUENCIES = {3: [61.0, 72.5, 90.0, 118.25, 150.0, 201.5], 6: [55.5, 66.0, 99.75, 120.0, 166.0, 230.25]}
AGREE = {n: [f + 0.01 for f in values] for n, values in FREQUENCIES.items()}   # a rerun that agrees, not a copy
ROWS = [(0.015, 0.7100, 250.0), (0.020, 0.7000, 245.0), (0.025, 0.6900, 240.0)]   # made up, not the benchmark's
STUBS = {
    "sbatch": 'n=$(cat "$STUB/next" 2>/dev/null || echo 3000); [ -e "$STUB/sbatch.fail.$n" ] && exit 1\n'
              'echo $((n + 1)) > "$STUB/next"; printf "%s\\n" "$*" >> "$STUB/sbatch.log"; echo "$n"\n',
    "scancel": 'printf "%s\\n" "$*" >> "$STUB/scancel.log"; exit "$(cat "$STUB/scancel.rc" 2>/dev/null || echo 0)"\n',
    "sacct": 'printf "%s\\n" "$*" >> "$STUB/sacct.log"; prev=; job=\n'
             'for a in "$@"; do [ "$prev" = -j ] && job=$a; prev=$a; done\n'
             'cat "$STUB/sacct.$job" 2>/dev/null; exit 0\n',
}


class Bench:
    """The benchmark's folders under rtsc/ as they stand on Hazel on 2026-12-14, and the stubs."""

    def __init__(self, tmp_path):
        self.work, self.home, self.stub = tmp_path / "rtsc", tmp_path / "home", tmp_path / "stub"
        self.stub.mkdir()
        for name, body in STUBS.items():
            (self.stub / name).write_text("#!/bin/bash\n" + body)
            (self.stub / name).chmod(0o755)
        for name in ("pw.x", "ph.x", "q2r.x", "matdyn.x"):          # the chain looks for them on PATH
            (self.stub / name).write_text("#!/bin/bash\nexit 99\n")
            (self.stub / name).chmod(0o755)
        self.base = self.work / f"{PREFIX}-full-nk4"
        assert TJ.chain(self.base, self.home).returncode == 0
        run = self.base / "run"
        (run / f"tmp/{PREFIX}.save").mkdir(parents=True)
        (run / f"tmp/_ph0/{PREFIX}.phsave").mkdir(parents=True)
        (run / f"tmp/_ph0/{PREFIX}.phsave/status_run.xml").write_text("<scratch/>\n")
        (run / f"tmp/{PREFIX}.a2Fsave").write_text(TP._a2fsave(5, 7, R.input_mesh(run / "scf_fit.in")))
        (run / f"tmp/{PREFIX}.save/data-file-schema.xml").write_text("<qes:espresso>one ground state</qes:espresso>\n")
        (run / f"tmp/{PREFIX}.save/wfc1.dat").write_bytes(b"\x01" * 256)
        (run / f"tmp/{PREFIX}.wfc1").write_bytes(b"\x00" * 64)
        for name in ("scf.out", "scf_fit.out"):
            (run / name).write_text(TP.qe_output("PWSCF"))
        (run / f"{PREFIX}.dyn0").write_text(TJ.dyn0_text(VECTORS, "   2   2   4"))
        TJ.write_results(run, 1, VECTORS, prefix=PREFIX)
        (run / "ph.out").write_text(TJ.ph_out([TJ.section(VECTORS[0], 18),
                                               TJ.section(VECTORS[1], 18, converged=3, failed=True)]))
        for n in M.Q_POINTS:
            split = TJ.make_split(self.work, self.base, n, name=M.name("a", n), prefix=PREFIX)
            self.finish(split, n, FREQUENCIES[n])
        for join_name in M.JOINS:
            self.make_join(join_name)

    def finish(self, folder, n, frequencies, pieces=None, failed=False):
        """What ph.x leaves in a folder that ran q-point n alone."""
        run = folder / "run"
        shutil.copy2(self.base / "run" / f"{PREFIX}.dyn0", run / f"{PREFIX}.dyn0")
        TJ.write_results(run, n, VECTORS, prefix=PREFIX)
        (run / f"{PREFIX}.dyn{n}").write_text(TC.dyn(VECTORS[n - 1], frequencies))
        total = PIECES[n] if pieces is None else pieces
        (run / "ph.out").write_text(TJ.ph_out([TJ.section(VECTORS[n - 1], total, converged=total - failed,
                                                          failed=failed)]))
        (run / "tmp/_ph0").mkdir(exist_ok=True)

    def make_join(self, join_name, rows=ROWS, lowest=40.0):
        """A joined run after q2r, matdyn and report, with q-points 3 and 6 from the split folders."""
        folder = self.work / f"{PREFIX}-{join_name}"
        run = folder / "run"
        if folder.exists():
            shutil.rmtree(folder)
        (run / "tmp").mkdir(parents=True)
        for name in ("package.json", "CHAIN_MODE.txt"):
            shutil.copy2(self.base / name, folder / name)
        for name in ("scf_fit.in", f"{PREFIX}.dyn0"):
            shutil.copy2(self.base / "run" / name, run / name)
        shutil.copy2(self.base / "run/tmp" / f"{PREFIX}.a2Fsave", run / "tmp" / f"{PREFIX}.a2Fsave")
        (run / "elph_dir").mkdir()
        for k in range(1, 7):
            if k in M.Q_POINTS:
                source = self.work / M.name("a", k) / "run"
                shutil.copy2(source / f"{PREFIX}.dyn{k}", run / f"{PREFIX}.dyn{k}")
                for path in (source / "elph_dir").glob(f"*.{k}"):
                    shutil.copy2(path, run / "elph_dir" / path.name)
            elif k == 1:
                (run / f"{PREFIX}.dyn1").write_text(TC.dyn(VECTORS[0], [lowest + 30, 150.0, 200.0], (1.5, 1.5, 1.5)))
            else:
                (run / f"{PREFIX}.dyn{k}").write_text(TC.dyn(VECTORS[k - 1], [lowest, 100.0, 140.0]))
        (run / "lambda").write_text(TC.couplings(rows))
        self.save_report(join_name)
        return run

    def save_report(self, join_name):
        run = self.work / f"{PREFIX}-{join_name}" / "run"
        (run / "report.json").write_text(json.dumps(R.report(run), indent=1))

    def run(self, step, *extra, scancel_rc=0):
        (self.stub / "scancel.rc").write_text(f"{scancel_rc}\n")
        env = {"PATH": f"{self.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "STUB": str(self.stub)}
        done = subprocess.run([sys.executable, str(SCRIPT), step, *extra, str(self.work)], capture_output=True,
                              text=True, env=env)
        return done.returncode, done.stdout, done.stderr

    def log(self, name):
        path = self.stub / f"{name}.log"
        return path.read_text().splitlines() if path.is_file() else []

    def jobs(self, n):
        return M.jobs_in((self.work / f"{M.name('d', n)}.ids").read_text())

    def state(self, n, state, elapsed="02:40:00"):
        (self.stub / f"sacct.{self.jobs(n)['ph']}").write_text(f"{state}|{elapsed}\n")

    def submitted(self):
        assert self.run("prepare")[0] == 0
        code, out, err = self.run("submit")
        assert code == 0, err
        return out, err

    def ran(self, frequencies=None, state="COMPLETED"):
        """Both reruns submitted, and finished by ph.x with the given frequencies (the split folders' by default)."""
        self.submitted()
        for n in M.Q_POINTS:
            self.finish(self.work / M.name("d", n), n, (frequencies or AGREE)[n])
            self.state(n, state)


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def snapshot(root):
    return TJ.snapshot(root)


# --- prepare --------------------------------------------------------------------------------------------------

def test_prepare_makes_the_two_folders_by_the_recipe_without_the_mixing_lines(bench):
    code, out, err = bench.run("prepare")
    assert (code, err) == (0, ""), err
    assert out.splitlines() == [f"q{n}: made {bench.work / M.name('d', n)}" for n in M.Q_POINTS]
    base_ph = (bench.base / "run/ph.in").read_text()
    for n in M.Q_POINTS:
        d, a = bench.work / M.name("d", n), bench.work / M.name("a", n)
        assert (d / "run/ph.in").read_text() == base_ph.replace(
            "recover  = .true.", f"recover  = .false.\n    start_q  = {n}\n    last_q   = {n}")
        mine, theirs = J.ph_settings(d / "run/ph.in"), J.ph_settings(a / "run/ph.in")
        assert {key for key in set(mine) | set(theirs) if mine.get(key) != theirs.get(key)} == {"alpha_mix(1)", "nmix_ph"}
        assert "alpha_mix(1)" not in mine and "nmix_ph" not in mine
        made = {name for name in snapshot(d) if not name.startswith("logs")}
        wanted = {name for name in snapshot(bench.base)
                  if name.split("/")[0] in ("pp", "package.json", "CHAIN_MODE.txt")
                  or (name.startswith("run/") and name.count("/") == 1 and name.endswith(".in"))
                  or (name.startswith("run/tmp") and not name.startswith("run/tmp/_ph0"))}
        assert made == wanted | {"run"}
        for name, digest in snapshot(d).items():
            if name != "run/ph.in" and not name.startswith("logs"):
                assert snapshot(bench.base)[name] == digest, name
        assert not (bench.work / f"{M.name('d', n)}.partial").exists()


def test_prepare_leaves_a_folder_that_exists_alone(bench):
    assert bench.run("prepare")[0] == 0
    before = snapshot(bench.work)
    code, out, err = bench.run("prepare")
    assert (code, err) == (0, "")
    assert out.splitlines() == [f"q{n}: {bench.work / M.name('d', n)} already exists, left alone" for n in M.Q_POINTS]
    assert snapshot(bench.work) == before


@pytest.mark.parametrize("fault, said", [
    ("a_ph_in", "is not"),
    ("partial", "is left from an attempt that did not finish"),
    ("smoke", "does not say mode=full"),
    ("two_recover", "times, not once"),
    ("no_a2fsave", "is missing"),
])
def test_prepare_refuses_and_creates_nothing(bench, fault, said):
    if fault == "a_ph_in":                                    # q-point 6's split folder ran with another setting
        path = bench.work / M.name("a", 6) / "run/ph.in"
        path.write_text(path.read_text().replace("1.0d-14", "1.0d-15"))
    elif fault == "partial":
        (bench.work / f"{M.name('d', 6)}.partial").mkdir()
    elif fault == "smoke":
        (bench.base / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    elif fault == "two_recover":
        path = bench.base / "run/ph.in"
        path.write_text(path.read_text().replace("recover  = .true.", "recover  = .true.\n ! recover  = .true."))
    elif fault == "no_a2fsave":
        (bench.base / "run/tmp" / f"{PREFIX}.a2Fsave").unlink()
    before = snapshot(bench.work)
    code, out, err = bench.run("prepare")
    assert code == 1 and out == "" and err.startswith("refusing: ") and said in err, (code, out, err)
    assert snapshot(bench.work) == before


def test_the_a_folders_ph_in_must_differ_from_the_base_in_the_recipe_alone(bench):
    """A change to tr2_ph in a split folder would make the rerun differ from it in more than the mixing."""
    path = bench.work / M.name("a", 3) / "run/ph.in"
    text = path.read_text()
    assert "1.0d-14" in text
    path.write_text(text.replace("1.0d-14", "1.0d-15"))
    code, _, err = bench.run("prepare")
    assert code == 1 and "would differ from it in more than the mixing" in err


# --- submit ---------------------------------------------------------------------------------------------------

def test_a_dry_run_shows_the_two_ph_jobs_and_submits_and_writes_nothing(bench):
    assert bench.run("prepare")[0] == 0
    before = {name: digest for name, digest in snapshot(bench.work).items() if "logs" not in name.split("/")}
    code, out, err = bench.run("submit", "--dry-run")
    assert code == 0, err
    sbatch = [line for line in err.splitlines() if line.startswith("sbatch ")]
    assert len(sbatch) == 8                                   # ph, q2r, matdyn and report for each folder
    for n, limit in ((3, "06:00:00"), (6, "13:00:00")):
        ph = [line for line in sbatch if "rtsc-zr6ga2ni-ph " in line and f"/{M.name('d', n)}/run " in line]
        assert len(ph) == 1 and f"--time={limit}" in ph[0] and 'mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out' in ph[0]
        assert "--ntasks=16" in ph[0] and "--partition=compute" in ph[0] and "--qos=normal" in ph[0]
    assert err.count("resuming at ph") == 2
    assert bench.log("sbatch") == [] and bench.log("scancel") == []
    assert not list(bench.work.glob("*.ids"))
    after = {name: digest for name, digest in snapshot(bench.work).items() if "logs" not in name.split("/")}
    assert after == before


def test_submit_sends_each_ph_job_and_cancels_the_three_behind_it(bench):
    out, _ = bench.submitted()
    sbatch = bench.log("sbatch")
    assert len(sbatch) == 8
    assert [line.split("--time=")[1].split()[0] for line in sbatch if "rtsc-zr6ga2ni-ph " in line] == \
        ["06:00:00", "13:00:00"]
    assert bench.jobs(3) == {"ph": "3000", "q2r": "3001", "matdyn": "3002", "report": "3003"}
    assert bench.jobs(6) == {"ph": "3004", "q2r": "3005", "matdyn": "3006", "report": "3007"}
    assert bench.log("scancel") == ["3001 3002 3003", "3005 3006 3007"]
    assert "q3: ph job 3000 submitted" in out and "q6: ph job 3004 submitted" in out
    assert "afterok" not in [line for line in sbatch if "rtsc-zr6ga2ni-ph " in line][0]


def test_a_second_submit_sends_nothing(bench):
    bench.submitted()
    code, out, err = bench.run("submit")
    assert code == 0, err
    assert out.count("was submitted already; left alone") == 2
    assert len(bench.log("sbatch")) == 8 and len(bench.log("scancel")) == 2


def test_submit_after_a_half_finished_submit_sends_only_what_is_missing(bench):
    assert bench.run("prepare")[0] == 0
    assert bench.run("submit")[0] == 0
    (bench.work / f"{M.name('d', 6)}.ids").unlink()
    code, out, err = bench.run("submit")
    assert code == 0, err
    assert "q3:" in out and "left alone" in out and "q6: ph job 3008 submitted" in out


def test_a_failed_scancel_is_reported_with_what_was_submitted(bench):
    assert bench.run("prepare")[0] == 0
    code, _, err = bench.run("submit", scancel_rc=1)
    assert code == 3 and err.splitlines()[-1].startswith("FAILED: q3: scancel 3001 3002 3003"), err
    assert "submitted: q3 ph job 3000. Look at squeue" in err
    assert bench.jobs(3)["ph"] == "3000"                     # kept, so a second submit does not send it again
    assert not (bench.work / f"{M.name('d', 6)}.ids").exists()


def test_a_chain_that_stops_after_ph_keeps_the_ph_job_so_it_is_not_sent_twice(bench):
    assert bench.run("prepare")[0] == 0
    (bench.stub / "sbatch.fail.3001").write_text("")         # sbatch refuses q-point 3's q2r job
    code, out, err = bench.run("submit")
    assert code == 3 and err.splitlines()[-1].startswith("FAILED: q3: the chain ended with status 1; "
                                                          "submitted: q3 ph job 3000. Look at squeue"), err
    assert bench.jobs(3) == {"ph": "3000"} and bench.log("scancel") == []
    assert not (bench.work / f"{M.name('d', 6)}.ids").exists()
    (bench.stub / "sbatch.fail.3001").unlink()
    code, out, err = bench.run("submit")                     # only q-point 6 goes now
    assert code == 0 and "was submitted already; left alone" in out and "q6: ph job 3001 submitted" in out, err
    assert len([line for line in bench.log("sbatch") if "rtsc-zr6ga2ni-ph " in line]) == 2


@pytest.mark.parametrize("fault, said", [
    ("unprepared", "run prepare first"),
    ("mixing", "sets alpha_mix(1)"),
    ("ground", "is missing or differs from"),
    ("ran", "already holds a phonon run"),
])
def test_submit_refuses_a_folder_that_is_not_ready_and_sends_nothing(bench, fault, said):
    if fault != "unprepared":
        assert bench.run("prepare")[0] == 0
    d = bench.work / M.name("d", 6)
    if fault == "mixing":
        (d / "run/ph.in").write_text((d / "run/ph.in").read_text().replace(
            "last_q   = 6", "last_q   = 6\n    alpha_mix(1) = 0.3"))
    elif fault == "ground":
        (d / "run/tmp" / f"{PREFIX}.a2Fsave").write_text("another fit\n")
    elif fault == "ran":
        (d / "run/ph.out").write_text("an earlier start\n")
    code, out, err = bench.run("submit")
    assert code == 1 and err.startswith("refusing: ") and said in err, (code, out, err)
    assert bench.log("sbatch") == [] and not list(bench.work.glob("*.ids"))


# --- check ----------------------------------------------------------------------------------------------------

def last(out):
    return out.splitlines()[-1]


def test_check_before_submit_cannot_judge(bench):
    assert bench.run("prepare")[0] == 0
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and ".ids is missing" in out


@pytest.mark.parametrize("state", ["PENDING", "RUNNING", "COMPLETING"])
def test_check_waits_for_a_job_that_is_queued_or_running(bench, state):
    bench.submitted()
    bench.state(3, "COMPLETED")
    bench.finish(bench.work / M.name("d", 3), 3, AGREE[3])
    bench.state(6, state, "00:10:00")
    code, out, _ = bench.run("check")
    assert code == 3 and last(out) == "RESULT: not yet: q-point 6 still queued or running"
    assert "lambda" not in out


def test_sacct_without_a_single_state_cannot_judge(bench):
    bench.submitted()
    code, out, _ = bench.run("check")
    assert code == 2 and "sacct gave no single state for job 3000" in last(out)
    assert any("-j 3000" in line and "--format=State,Elapsed" in line for line in bench.log("sacct"))


@pytest.mark.parametrize("fault, said", [
    ("TIMEOUT", "the job ended TIMEOUT"),
    ("CANCELLED by 1234", "the job ended CANCELLED"),
    ("FAILED", "the job ended FAILED"),
    ("no_convergence", "No convergence has been achieved"),
    ("short", "pieces kept and"),
    ("no_elph", "has no files for q-point 6"),
    ("another_ground", "is missing or differs from"),
])
def test_a_rerun_that_did_not_finish_cleanly_gives_no_evidence_and_no_lambda(bench, fault, said):
    bench.ran()
    d = bench.work / M.name("d", 6)
    if fault in ("TIMEOUT", "CANCELLED by 1234", "FAILED"):
        bench.state(6, fault)
    elif fault == "no_convergence":
        bench.finish(d, 6, FREQUENCIES[6], failed=True)
    elif fault == "short":
        (d / "run/ph.out").write_text(TJ.ph_out([TJ.section(VECTORS[5], 27, converged=20)]))
    elif fault == "no_elph":
        shutil.rmtree(d / "run/elph_dir")
    elif fault == "another_ground":
        (d / "run/tmp" / f"{PREFIX}.save/data-file-schema.xml").write_text("<qes:espresso>another</qes:espresso>\n")
    for join_name in M.JOINS:                                 # nothing past this point may be read
        (bench.work / f"{PREFIX}-{join_name}" / "run/report.json").unlink()
    code, out, _ = bench.run("check")
    assert code == 5 and last(out).startswith("RESULT: no evidence from q-point 6; no lambda read"), out
    assert said in out and "lambda " not in out.replace("no lambda read", "")


def test_a_rerun_outside_the_limit_stops_before_any_lambda_is_read(bench):
    moved = {**AGREE, 3: [f + (0.2 if i == 2 else 0.0) for i, f in enumerate(FREQUENCIES[3])]}
    bench.ran(moved)
    for join_name in M.JOINS:
        (bench.work / f"{PREFIX}-{join_name}" / "run/report.json").unlink()
    code, out, _ = bench.run("check")
    assert code == 4 and last(out).startswith("RESULT: OUTSIDE: q-point 3 moved by more than 0.1 cm-1"), out
    assert "worst difference from zr6ga2ni-q3-a 0.2000 cm-1 (limit 0.1): OUTSIDE" in out
    assert "worst difference from zr6ga2ni-q6-a 0.0100 cm-1 (limit 0.1): within" in out
    assert "lambda " not in out.replace("no lambda read", "")


def test_outside_wins_over_a_rerun_still_running(bench):
    moved = {**AGREE, 6: [f + 0.5 for f in FREQUENCIES[6]]}
    bench.ran(moved)
    bench.state(3, "RUNNING")
    code, out, _ = bench.run("check")
    assert code == 4 and "q-point 6 moved" in last(out)


def test_a_rerun_byte_for_byte_its_split_folders_file_cannot_be_judged(bench):
    bench.ran()
    shutil.copy2(bench.work / M.name("a", 3) / "run" / f"{PREFIX}.dyn3", bench.work / M.name("d", 3) / "run" / f"{PREFIX}.dyn3")
    code, out, _ = bench.run("check")
    assert code == 2 and "it is not the output of a separate run" in last(out)


def test_both_reruns_agree_and_both_joins_pass(bench):
    within = {n: [f + 0.05 for f in values] for n, values in FREQUENCIES.items()}
    bench.ran(within)
    code, out, err = bench.run("check")
    assert code == 0, (out, err)
    assert "pieces 0 + 18 = 18; 6 modes; worst difference from zr6ga2ni-q3-a 0.0500 cm-1 (limit 0.1): within" in out
    assert "pieces 0 + 27 = 27; 6 modes" in out
    assert "zr6ga2ni-joined: lambda 0.7000 at 0.020 Ry, omega_log 245.0 K, lowest mode 40.0 cm-1: passes" in out
    assert "zr6ga2ni-joined-g: lambda 0.7000" in out and "relative difference of the two lambdas: 0.00%" in out
    assert last(out) == "RESULT: PASSES: both joins pass rule 1, under the deviation recorded on 2026-12-14"


@pytest.mark.parametrize("lam, passes", [(0.56, True), (0.84, True), (0.5599, False), (0.8401, False)])
def test_rule_1_is_inclusive_at_both_edges(bench, lam, passes):
    bench.ran()
    bench.make_join("joined-g", rows=[(0.015, 0.71, 250.0), (0.020, lam, 245.0), (0.025, 0.69, 240.0)])
    code, out, _ = bench.run("check")
    assert code == (0 if passes else 1), out
    if not passes:
        assert "zr6ga2ni-joined-g: lambda" in out and "fails: lambda is outside 0.56 to 0.84" in out
        assert last(out) == "RESULT: FAILS: zr6ga2ni-joined-g fails rule 1"
        assert "zr6ga2ni-joined: lambda 0.7000 at 0.020 Ry, omega_log 245.0 K, lowest mode 40.0 cm-1: passes" in out


def test_an_imaginary_mode_fails_rule_1(bench):
    bench.ran()
    bench.make_join("joined", lowest=-6.0)
    code, out, _ = bench.run("check")
    assert code == 1 and "zr6ga2ni-joined: " in out and "fails: it has an imaginary mode" in out
    assert last(out) == "RESULT: FAILS: zr6ga2ni-joined fails rule 1"


def test_a_lambda_table_without_0_020_fails_rule_1(bench):
    bench.ran()
    bench.make_join("joined", rows=[(0.015, 0.71, 250.0), (0.025, 0.69, 240.0)])
    code, out, _ = bench.run("check")
    assert code == 1 and "its headline broadening is 0.015 Ry, not 0.020" in out


def test_a_report_json_that_a_fresh_report_does_not_reproduce_cannot_be_judged(bench):
    bench.ran()
    path = bench.work / f"{PREFIX}-joined" / "run/report.json"
    saved = json.loads(path.read_text())
    saved["headline"]["lambda"] = 0.7001
    path.write_text(json.dumps(saved, indent=1))
    code, out, _ = bench.run("check")
    assert code == 2 and "differs from a fresh report" in last(out) and "in headline" in last(out)


def test_a_join_that_did_not_take_q3_from_the_split_folder_cannot_be_judged(bench):
    bench.ran()
    held = bench.work / f"{PREFIX}-joined-g" / "run" / f"{PREFIX}.dyn3"
    held.write_text(TC.dyn(VECTORS[2], [f + 1.0 for f in FREQUENCIES[3]]))
    bench.save_report("joined-g")
    code, out, _ = bench.run("check")
    assert code == 2 and "the join did not take q-point 3 from zr6ga2ni-q3-a" in last(out)
    assert "lambda " not in out


def test_a_rerun_whose_ph_in_was_changed_gives_no_evidence(bench):
    bench.ran()
    path = bench.work / M.name("d", 3) / "run/ph.in"
    path.write_text(path.read_text().replace("last_q   = 3", "last_q   = 3\n    nmix_ph  = 8"))
    code, out, _ = bench.run("check")
    assert code == 5 and "sets nmix_ph" in out


def test_a_rerun_with_another_setting_gives_no_evidence(bench):
    """Not only the mixing: any setting but recover, start_q and last_q must be the base's."""
    bench.ran()
    path = bench.work / M.name("d", 6) / "run/ph.in"
    path.write_text(path.read_text().replace("1.0d-14", "1.0d-12"))
    code, out, _ = bench.run("check")
    assert code == 5 and "differs from what the rerun needs in tr2_ph" in out


def test_submit_refuses_a_folder_with_another_setting(bench):
    assert bench.run("prepare")[0] == 0
    path = bench.work / M.name("d", 3) / "run/ph.in"
    path.write_text(path.read_text().replace("1.0d-14", "1.0d-12"))
    code, _, err = bench.run("submit")
    assert code == 1 and "differs from what the rerun needs in tr2_ph" in err and bench.log("sbatch") == []


def test_a_copy_cut_short_stops_prepare_and_leaves_the_partial_folder(bench, monkeypatch, capsys):
    copy2 = shutil.copy2

    def short(source, target, *args, **kwargs):
        done = copy2(source, target, *args, **kwargs)
        if Path(source).name == f"{PREFIX}.wfc1":
            Path(done).write_bytes(b"\x00" * 10)
        return done

    monkeypatch.setattr(M.shutil, "copy2", short)
    assert M.main(["prepare", str(bench.work)]) == 3
    err = capsys.readouterr().err
    assert err.startswith("FAILED: q3: ") and "is missing or not the size of" in err
    assert (bench.work / f"{M.name('d', 3)}.partial").is_dir() and not (bench.work / M.name("d", 3)).exists()


def test_a_join_that_is_not_a_full_run_fails_rule_1(bench):
    bench.ran()
    (bench.work / f"{PREFIX}-joined" / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    bench.save_report("joined")
    code, out, _ = bench.run("check")
    assert code == 1 and "fails: its mode is smoke, not full" in out


def test_a_join_whose_coupling_is_not_on_the_fit_mesh_fails_rule_1(bench):
    bench.ran()
    run = bench.work / f"{PREFIX}-joined-g" / "run"
    (run / "tmp" / f"{PREFIX}.a2Fsave").write_text(TP._a2fsave(5, 7, (2, 2, 2)))
    bench.save_report("joined-g")
    code, out, _ = bench.run("check")
    assert code == 1 and "fails: its coupling is not shown to be on the fit mesh" in out


def test_a_split_folder_changed_after_prepare_cannot_be_judged(bench):
    bench.ran()
    path = bench.work / M.name("a", 6) / "run/ph.in"
    path.write_text(path.read_text().replace("nmix_ph  = 8", "nmix_ph  = 4"))
    code, out, _ = bench.run("check")
    assert code == 2 and "more than the mixing" in last(out)


def test_a_fault_of_the_tool_is_not_a_verdict(bench, monkeypatch, capsys):
    bench.ran()
    monkeypatch.setenv("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("STUB", str(bench.stub))
    monkeypatch.setattr(M, "rule1", lambda run: 1 / 0)
    assert M.main(["check", str(bench.work)]) == 6
    assert capsys.readouterr().out.splitlines()[-1] == "RESULT: this tool failed (traceback above); no verdict"


# --- the script itself ----------------------------------------------------------------------------------------

def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "json", "os", "shutil", "subprocess", "sys", "traceback", "pathlib",
                         "compare_phonon_runs", "join_phonon_q_points", "phonon_chain_report"}


def test_the_rules_are_the_ones_written_down_before_the_reruns():
    """The limits, the q-points and rule 1 are constants of the script and stand in the plan's own section."""
    assert M.Q_POINTS == (3, 6) and M.LIMITS == {3: "06:00:00", 6: "13:00:00"} and M.RULE1_LAMBDA == (0.56, 0.84)
    assert M.compare.FREQUENCY_LIMIT_CM1 == 0.1 and M.report.HEADLINE_BROADENING_RY == 0.020
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    heading = "## Mixing reruns of q-points 3 and 6, and rule 1 on both joins, 2026-12-14"
    assert plan.count(heading) == 1
    section = plan.split(heading)[1].split("\n## ")[0]
    for needed in ("limit of **06:00:00** for q-point 3 and **13:00:00** for q-point 6", "within **0.1 cm⁻¹**",
                   "from **0.56 to 0.84** inclusive", "both must pass.**", "scripts/hpc/mixing_check.py"):
        assert needed in section, needed
    for option in ("--limit", "--tol", "--lambda"):
        assert option not in SCRIPT.read_text(encoding="utf-8")
