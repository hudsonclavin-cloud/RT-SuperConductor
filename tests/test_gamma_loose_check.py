"""scripts/hpc/gamma_loose_check.py: the run of the benchmark's Γ alone at the looser stopping test.

Every test runs the script as the owner will, on folders laid out as on Hazel (tests/test_mixing_check.py builds
them with the benchmark's own inputs: the published benchmark, not a candidate), with zr6ga2ni-q1-td and
zr6ga2ni-q1-ta made and submitted by scripts/hpc/gamma_threshold_check.py itself, and with sbatch, scancel and
sacct replaced by stubs. The frequencies are made up, except that the three pairs of files the script reads again
are made to differ by the 3.0913, 1.7065 and 0.0466 cm-1 it expects of them. What the script takes from
scripts/hpc/threshold_check.py unchanged (its submit, its reading of a run) is tested in tests/test_threshold_check.py;
these tests cover what differs here and that the borrowed code is what runs.
"""
import ast
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import test_compare_phonon_runs as TC  # noqa: E402
import test_gamma_threshold_check as TG  # noqa: E402
import test_join_phonon_q_points as TJ  # noqa: E402
import test_mixing_check as TM  # noqa: E402
import test_threshold_check as TT  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/gamma_loose_check.py"
_spec = importlib.util.spec_from_file_location("gamma_loose_check", SCRIPT)
L = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L)
PREFIX, GAMMA = TM.PREFIX, TM.VECTORS[0]
TD1 = TG.BASE1[:-1] + [TG.BASE1[-1] - 1.7065]           # zr6ga2ni-q1-td's: 1.7065 cm-1 from zr6ga2ni-full-nk4
TA1 = TD1[:-1] + [TD1[-1] + 0.0466]                     # zr6ga2ni-q1-ta's: 0.0466 cm-1 from zr6ga2ni-q1-td
LD1 = TG.BASE1[:-1] + [TG.BASE1[-1] + 0.001]            # a run that repeats zr6ga2ni-full-nk4 to 0.001 cm-1
LD_TRANSLATIONS = (-12.0, -12.0, 13.0)
STARTED = "19Dec2026 at 20: 1: 2"
# SHA-256 of the rules subsection of the section of docs/hazel-candidates.md on this run, with every run of white
# space made one space, and of the text of scripts/hpc/gamma_loose_check.py. Item 5 of those rules says what they
# are for. Change them only in a commit made before the run is submitted; after that, only in a commit that names
# the fault it corrects.
RULES_SHA256 = "388ebdc54c49ed4d5c60c510fd1bc59f15834c7d98427ccf4b72ebd80fac7e6c"
SCRIPT_SHA256 = "5cd0dc6e5b5d44b372cd353f0488963832587d77d1c68ab4b159e39950dccea4"


class Bench(TG.Bench):
    """Hazel after the two Γ runs of 2026-12-17: zr6ga2ni-q1-td and zr6ga2ni-q1-ta made, submitted and ended."""

    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        assert TG.Bench.run(self, "prepare")[0] == 0 and TG.Bench.run(self, "submit")[0] == 0
        TG.Bench.end(self, "td", TD1)
        TG.Bench.end(self, "ta", TA1, translations=(-1.0, -1.0, 1.5))
        assert len(self.log("sbatch")) == 8

    def run(self, step, *extra, scancel_rc=0, shell=None):
        (self.stub / "scancel.rc").write_text(f"{scancel_rc}\n")
        env = {"PATH": f"{self.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "STUB": str(self.stub)}
        env.update(shell or {})
        done = subprocess.run([sys.executable, str(SCRIPT), step, *extra, str(self.work)], capture_output=True,
                              text=True, env=env, preexec_fn=TT.as_at_a_terminal)
        return done.returncode, done.stdout, done.stderr

    def ids(self, key):
        return TM.M.jobs_in((self.work / f"{L.folder(key)}.ids").read_text())

    def submitted(self):
        assert self.run("prepare")[0] == 0
        code, out, err = self.run("submit")
        assert code == 0, err
        return out, err

    def ended(self, frequencies=LD1, state="COMPLETED", translations=LD_TRANSLATIONS, **ph):
        """The run submitted, and what its job leaves: ph.x's files, the job's log, and sacct's line for it."""
        self.submitted()
        folder = self.work / L.folder("ld")
        self.at_gamma(folder, frequencies, translations)
        ph.setdefault("vector", GAMMA)
        ph.setdefault("started", STARTED)
        (folder / "run/ph.out").write_text(TT.ph_out("1.0E-14", 0.7, **ph))
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{self.ids('ld')['ph']}.err").write_text("")
        self.state("ld", state, "03:00:00", "c003n01")


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def last(out):
    return out.splitlines()[-1]


def moved(delta):
    """zr6ga2ni-q1-td's frequencies with its highest mode moved by delta."""
    return TD1[:-1] + [TD1[-1] + delta]


# --- what runs ------------------------------------------------------------------------------------------------

def test_the_script_runs_threshold_check_unchanged_with_four_names_set():
    assert Path(L.T.__file__) == ROOT / "scripts/hpc/threshold_check.py"
    assert hashlib.sha256(Path(L.T.__file__).read_bytes()).hexdigest() == TT.SCRIPT_SHA256
    assert L.T is not sys.modules.get("threshold_check") and L.T is not TT.T and L.T is not TG.G.T
    assert (L.T.N, L.T.RUNS, L.T.EARLIER_WORST, L.T.wanted_ph_in) == (1, L.RUNS, "3.0913", L.wanted_ph_in)
    assert set(TG.G.T.RUNS) == {"td", "ta"} and TT.T.N == 3 and set(TT.T.RUNS) == {"r", "td", "ta"}
    assert L.folder("ld") == "zr6ga2ni-q1-ld" and L.run_of("base") == "zr6ga2ni-full-nk4"
    assert (L.run_of("full"), L.run_of("smoke"), L.run_of("a")) == ("zr6ga2ni-full", "zr6ga2ni-smoke", "zr6ga2ni-q1-a")


# --- prepare --------------------------------------------------------------------------------------------------

def test_prepare_makes_the_folder_with_td_s_ph_in_at_the_looser_test(bench):
    code, out, err = bench.run("prepare")
    assert code == 0, err
    base = (bench.base / "run/ph.in").read_text()
    loose, tight = "tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-18"
    made = (bench.work / "zr6ga2ni-q1-ld/run/ph.in").read_text()
    assert made == base.replace("recover  = .true.", "recover  = .false.\n    start_q  = 1\n    last_q   = 1")
    assert made.count(loose) == 1 and (bench.work / "zr6ga2ni-q1-td/run/ph.in").read_text() == made.replace(loose, tight)
    assert "alpha_mix" not in made
    assert out.splitlines() == [f"ld: made {bench.work / 'zr6ga2ni-q1-ld'} (tr2_ph = 1.0d-14, default mixing)"]
    assert not (bench.work / "zr6ga2ni-q1-ld/run/tmp/_ph0").exists()
    TM.M.check_same_ground(bench.base, bench.work / "zr6ga2ni-q1-ld", with_dyn0=False)


@pytest.mark.parametrize("fault, said", [
    ("recipe", "zr6ga2ni-q1-a/run/ph.in is not"),
    ("loose", "holds the line 'tr2_ph   = 1.0d-14' 0 times, not once"),
    ("no_a", "zr6ga2ni-q1-a/run/ph.in is missing"),
    ("td_ph_in", "zr6ga2ni-q1-td/run/ph.in is not this run's ph.in with its tr2_ph line changed to 1.0d-18"),
    ("no_td", "zr6ga2ni-q1-td/run/ph.in is missing"),
    ("smoke", "CHAIN_MODE.txt does not say mode=full"),
    ("no_pp", "zr6ga2ni-full-nk4/pp is missing"),
    ("no_package.json", "zr6ga2ni-full-nk4/package.json is missing"),
    ("no_run/tmp/zr6ga2ni.a2Fsave", "zr6ga2ni-full-nk4/run/tmp/zr6ga2ni.a2Fsave is missing"),
    ("no_run/tmp/zr6ga2ni.save/data-file-schema.xml",
     "zr6ga2ni-full-nk4/run/tmp/zr6ga2ni.save/data-file-schema.xml is missing"),
    ("partial", "zr6ga2ni-q1-ld.partial is left from an attempt that did not finish"),
])
def test_prepare_refuses_and_creates_nothing(bench, fault, said):
    a_ph, base_ph, td_ph = (bench.work / "zr6ga2ni-q1-a/run/ph.in", bench.base / "run/ph.in",
                            bench.work / "zr6ga2ni-q1-td/run/ph.in")
    if fault == "recipe":
        a_ph.write_text(a_ph.read_text().replace("alpha_mix(1) = 0.3", "alpha_mix(1) = 0.2"))
    elif fault == "loose":
        for path in (base_ph, a_ph):
            path.write_text(path.read_text().replace("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-16"))
    elif fault == "no_a":
        a_ph.unlink()
    elif fault == "td_ph_in":
        td_ph.write_text(td_ph.read_text().replace("tr2_ph   = 1.0d-18", "tr2_ph   = 1.0d-17"))
    elif fault == "no_td":
        td_ph.unlink()
    elif fault == "smoke":
        (bench.base / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    elif fault == "no_pp":
        shutil.rmtree(bench.base / "pp")
    elif fault.startswith("no_"):          # without the check, copying would fail and leave a .partial folder
        (bench.base / fault[len("no_"):]).unlink()
    else:
        (bench.work / "zr6ga2ni-q1-ld.partial").mkdir()
    before = TT.snapshot(bench.work)
    code, _, err = bench.run("prepare")
    assert code == 1 and said in err, err
    assert TT.snapshot(bench.work) == before


def test_prepare_stops_when_the_ph_in_does_not_read_back_as_written(bench, monkeypatch):
    real_build, real_text, built = L.mixing.build, L.join.text_of, []

    def build(*args):
        real_build(*args)
        built.append(True)

    def text_of(path):                     # a file system that loses a line of the ph.in once build is done
        text = real_text(path)
        if built and Path(path).name == "ph.in" and ".partial" in str(path):
            return text.replace("tr2_ph", "lost")
        return text

    monkeypatch.setattr(L.mixing, "build", build)
    monkeypatch.setattr(L.join, "text_of", text_of)
    with pytest.raises(L.Failed, match=r"ld: .*zr6ga2ni-q1-ld\.partial/run/ph\.in is not what was written"):
        L.prepare(bench.work)
    assert not (bench.work / "zr6ga2ni-q1-ld").exists() and (bench.work / "zr6ga2ni-q1-ld.partial").is_dir()


def test_prepare_leaves_a_folder_that_exists_alone(bench):
    assert bench.run("prepare")[0] == 0
    before = TT.snapshot(bench.work)
    code, out, _ = bench.run("prepare")
    assert code == 0 and out.count("already exists, left alone") == 1
    assert TT.snapshot(bench.work) == before


# --- submit ---------------------------------------------------------------------------------------------------

def test_a_dry_run_shows_the_ph_job_and_submits_nothing_and_records_no_job(bench):
    assert bench.run("prepare")[0] == 0
    code, out, err = bench.run("submit", "--dry-run")
    assert code == 0, err
    ph = [line for line in out.splitlines() if line.startswith("sbatch ") and "--job-name=rtsc-zr6ga2ni-ph " in line]
    assert len(ph) == 1
    assert f"--chdir={bench.work / 'zr6ga2ni-q1-ld'}/run " in ph[0]
    assert "--time=08:00:00 " in ph[0] and "--constraint=cascadelake " in ph[0] and "--ntasks=16 " in ph[0]
    assert '--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"' in ph[0] and "--mem" not in ph[0]
    assert f"== ld: {bench.work / 'zr6ga2ni-q1-ld'}, time limit 08:00:00" in out
    assert len(bench.log("sbatch")) == 8 and bench.log("scancel")[2:] == []
    assert not (bench.work / "zr6ga2ni-q1-ld.ids").exists() and not list(bench.work.glob("*.submitting"))


def test_submit_sends_the_ph_job_and_cancels_the_three_behind_it(bench):
    ids = {key: (bench.work / f"zr6ga2ni-q1-{key}.ids").read_bytes() for key in ("td", "ta")}
    out, _ = bench.submitted()
    sent = bench.log("sbatch")[8:]
    assert len(sent) == 4 and sum("--job-name=rtsc-zr6ga2ni-ph " in line for line in sent) == 1
    assert all("--constraint=cascadelake" in line for line in sent)
    assert bench.ids("ld")["ph"] == "3008" and bench.log("scancel")[2:] == ["3009 3010 3011"]
    assert not list(bench.work.glob("*.submitting")) and "ld: ph job 3008 submitted" in out
    assert {key: (bench.work / f"zr6ga2ni-q1-{key}.ids").read_bytes() for key in ("td", "ta")} == ids


def test_a_second_submit_sends_nothing(bench):
    bench.submitted()
    code, out, _ = bench.run("submit")
    assert code == 0 and out.count("was submitted already; left alone") == 1 and len(bench.log("sbatch")) == 12


def test_a_marker_left_beside_the_folder_stops_submit(bench):
    assert bench.run("prepare")[0] == 0
    (bench.work / "zr6ga2ni-q1-ld.submitting").write_text("submit began on machine x, process 1, mark 0\n")
    code, _, err = bench.run("submit")
    assert code == 1 and "zr6ga2ni-q1-ld.submitting is left" in err and len(bench.log("sbatch")) == 8


# --- check ----------------------------------------------------------------------------------------------------

def test_check_before_submit_cannot_judge(bench):
    assert bench.run("prepare")[0] == 0
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and "zr6ga2ni-q1-ld.ids is missing" in out


def test_the_lines_of_check_and_the_result_above(bench):
    bench.ended()
    code, out, err = bench.run("check")
    assert code == 0, (out, err)
    assert out.splitlines() == [
        "loose, default mixing, Γ alone (zr6ga2ni-q1-ld): job 3008 COMPLETED after 03:00:00 on c003n01; ph.out says "
        "ph.x started 19Dec2026 20:1:2; 18 pieces converged in 54 iterations; alpha_mix 0.700; highest last "
        "|ddv_scf|^2 4.000E-15, asked for 1.000E-14",
        "program, version, MPI processes, pools and threads per process: zr6ga2ni-q1-td ('PHONON', '7.6', 4, 4, 1); "
        "zr6ga2ni-full-nk4 ('PHONON', '7.6', 4, 4, 1)",
        "read again, worst differences as printed on 2026-12-19: zr6ga2ni-full-nk4 against zr6ga2ni-q1-a 3.0913 cm-1; "
        "zr6ga2ni-full-nk4 against zr6ga2ni-q1-td 1.7065 cm-1; zr6ga2ni-q1-td against zr6ga2ni-q1-ta 0.0466 cm-1",
        "tr2_ph alone in ph.in, zr6ga2ni-q1-ld against zr6ga2ni-q1-td: 3 modes; worst difference 1.7075 cm-1 (read "
        "against 0.5; from 0.45 to 0.55 not told apart)",
        "  zone-centre translations in cm-1, printed with no limit on them: first -12.0000, -12.0000, 13.0000; second "
        "-1.5000, -1.5000, 2.0000",
        "Γ alone against Γ in the all-q run, zr6ga2ni-q1-ld against zr6ga2ni-full-nk4: 3 modes; worst difference "
        "0.0010 cm-1 (no limit applies)",
        "  zone-centre translations in cm-1, printed with no limit on them: first -12.0000, -12.0000, 13.0000; second "
        "-12.9240, -12.9240, 13.7694",
        "RESULT: ABOVE 0.5: zr6ga2ni-q1-ld and zr6ga2ni-q1-td, whose ph.in files differ in their tr2_ph line alone, "
        "differ at Γ by 1.7075 cm-1 at their worst mode, above 0.55. No limit or rule is changed by this. The owner "
        "decides what follows"]
    assert "lambda" not in out


# delta: how far the new run's highest mode stands from zr6ga2ni-q1-td's; the worst difference is its size
@pytest.mark.parametrize("delta, code, name", [
    (0.2, 4, "BELOW 0.5"), (-0.2, 4, "BELOW 0.5"), (0.4499, 4, "BELOW 0.5"), (0.45, 7, "NEAR 0.5"),
    (0.5, 7, "NEAR 0.5"), (-0.5, 7, "NEAR 0.5"), (0.55, 7, "NEAR 0.5"), (0.5501, 0, "ABOVE 0.5"),
    (1.0, 0, "ABOVE 0.5"),
])
def test_the_three_results_and_their_edges(bench, delta, code, name):
    bench.ended(moved(delta))
    got, out, err = bench.run("check")
    assert got == code and last(out).startswith(f"RESULT: {name}: "), (got, out, err)
    assert f"differ at Γ by {abs(delta):.4f} cm-1 at their worst mode" in last(out)
    assert f"worst difference {abs(delta):.4f} cm-1 (read against 0.5" in out
    route = f"{1.7065 - delta:.4f}"                     # the run against zr6ga2ni-full-nk4, from the test's own numbers
    assert f"zr6ga2ni-q1-ld against zr6ga2ni-full-nk4: 3 modes; worst difference {route} cm-1 (no limit applies)" in out
    assert last(out).endswith("No limit or rule is changed by this. The owner decides what follows")


@pytest.mark.parametrize("state", ["PENDING", "RUNNING", "COMPLETING"])
def test_check_waits_for_the_job(bench, state):
    bench.ended()
    bench.state("ld", state, "00:10:00", "None assigned")
    code, out, _ = bench.run("check")
    assert code == 3 and last(out) == "RESULT: not yet: zr6ga2ni-q1-ld still queued or running"
    assert "loose, default mixing, Γ alone (zr6ga2ni-q1-ld): job 3008 " + state + " after 00:10:00: waiting" in out
    assert "tr2_ph alone" not in out and "Γ alone against" not in out


@pytest.mark.parametrize("fault, said", [
    ("base_a", "zr6ga2ni-full-nk4 and zr6ga2ni-q1-a now differ by 3.0912 cm-1 at their worst mode, not by the "
               "3.0913 printed on 2026-12-19"),
    ("base_td", "zr6ga2ni-full-nk4 and zr6ga2ni-q1-td now differ by 1.7066 cm-1 at their worst mode, not by the "
                "1.7065 printed on 2026-12-19"),
    ("td_ta", "zr6ga2ni-q1-td and zr6ga2ni-q1-ta now differ by 0.0467 cm-1 at their worst mode, not by the 0.0466 "
              "printed on 2026-12-19"),
    ("no_ta", "zr6ga2ni-q1-ta/run/zr6ga2ni.dyn1 is not a file"),
    ("not_gamma", "as its first q-vector, not Γ"),
    ("td_setup", "starts the q-point"),
    ("td_ph_in", "zr6ga2ni-q1-td/run/ph.in is not this run's ph.in"),
    ("a_ph_in", "zr6ga2ni-q1-a/run/ph.in is not"),
])
def test_the_files_read_again_must_be_what_they_were(bench, fault, said):
    bench.ended()
    run = {key: bench.work / L.run_of(key) / "run" for key in ("base", "a", "td", "ta")}
    if fault == "base_a":
        (run["a"] / f"{PREFIX}.dyn1").write_text(TC.dyn(GAMMA, TG.A1[:-1] + [TG.A1[-1] - 0.0001],
                                                        TG.TRANSLATIONS["a"]))
    elif fault == "base_td":
        (run["td"] / f"{PREFIX}.dyn1").write_text(TC.dyn(GAMMA, TD1[:-1] + [TD1[-1] - 0.0001], (-1.5, -1.5, 2.0)))
    elif fault == "td_ta":
        (run["ta"] / f"{PREFIX}.dyn1").write_text(TC.dyn(GAMMA, TA1[:-1] + [TA1[-1] + 0.0001], (-1.0, -1.0, 1.5)))
    elif fault == "no_ta":
        (run["ta"] / f"{PREFIX}.dyn1").unlink()
    elif fault == "not_gamma":
        (run["base"] / f"{PREFIX}.dyn0").write_text(TJ.dyn0_text([TM.VECTORS[1], GAMMA] + TM.VECTORS[2:], "   2   2   4"))
    elif fault == "td_setup":
        (run["td"] / "ph.out").write_text(TJ.ph_out([TJ.section(TM.VECTORS[1], 18)]))
    elif fault == "td_ph_in":
        path = run["td"] / "ph.in"
        path.write_text(path.read_text().replace("tr2_ph   = 1.0d-18", "tr2_ph   = 1.0d-17"))
    else:
        path = run["a"] / "ph.in"
        path.write_text(path.read_text().replace("alpha_mix(1) = 0.3", "alpha_mix(1) = 0.2"))
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and said in last(out), out


@pytest.mark.parametrize("fault, said", [
    ("ph_out_of_base", "is byte for byte the ph.out of zr6ga2ni-full-nk4; a run of its own prints its own start time, "
                       "so this file is not counted as this run's"),
    ("ph_out_of_td", "is byte for byte the ph.out of zr6ga2ni-q1-td; a run of its own prints its own start time"),
    ("ph_out_of_ta", "is byte for byte the ph.out of zr6ga2ni-q1-ta; a run of its own prints its own start time"),
    ("ph_out_of_a", "is byte for byte the ph.out of zr6ga2ni-q1-a"),
    ("ph_out_of_full", "is byte for byte the ph.out of zr6ga2ni-full; a run of its own prints its own start time"),
    ("ph_out_of_smoke", "is byte for byte the ph.out of zr6ga2ni-smoke; a run of its own prints its own start time"),
    ("dyn_of_base", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-full-nk4; even an unchanged repeat "
                    "at q-point 3 wrote figures of its own, 0.0001 cm-1 from its run's, so this file is not counted as "
                    "this run's"),
    ("dyn_of_a", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-q1-a; even an unchanged repeat"),
    ("dyn_of_td", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-q1-td; even an unchanged repeat"),
    ("dyn_of_ta", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-q1-ta; even an unchanged repeat"),
    ("dyn_of_full", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-full; even an unchanged repeat"),
    ("dyn_of_smoke", "zr6ga2ni.dyn1 is byte for byte the zr6ga2ni.dyn1 of zr6ga2ni-smoke; even an unchanged repeat"),
    ("tight", "gives its convergence threshold as 1.000E-18, not 1.000E-14"),
    ("mixing", "prints alpha_mix as [0.3], not 0.7 alone"),
    ("two_pools", "gives the program, version, MPI processes, pools and threads per process as"),
    ("ph_in", "is not the ph.in the run 'ld' needs"),
    ("wrong_q", "is not for the q-vector"),
    ("failed", "the job ended FAILED"),
])
def test_a_run_that_is_not_clean_gives_no_evidence(bench, fault, said):
    bench.ended()
    run = bench.work / "zr6ga2ni-q1-ld/run"
    others = {key: bench.work / L.run_of(key) / "run" for key in ("base", "a", "td", "ta", "full", "smoke")}
    assert not others["full"].exists() and not others["smoke"].exists()     # the bench has no such folders
    if fault.startswith("ph_out_of_"):
        # The others' own ph.out files are refused on their threshold or their pieces before any copy is looked
        # for; the copy checks are for a file that would pass those, so the two files are made one.
        other = others[fault[len("ph_out_of_"):]]
        other.mkdir(parents=True, exist_ok=True)
        (other / "ph.out").write_bytes((run / "ph.out").read_bytes())
    elif fault.startswith("dyn_of_"):
        other = others[fault[len("dyn_of_"):]] / f"{PREFIX}.dyn1"
        if other.is_file():
            (run / f"{PREFIX}.dyn1").write_bytes(other.read_bytes())
        else:                                                               # full and smoke: the two files made one
            other.parent.mkdir(parents=True)
            other.write_bytes((run / f"{PREFIX}.dyn1").read_bytes())
    elif fault == "tight":
        (run / "ph.out").write_text(TT.ph_out("1.0E-18", 0.7, vector=GAMMA, started=STARTED))
    elif fault == "mixing":
        (run / "ph.out").write_text(TT.ph_out("1.0E-14", 0.3, vector=GAMMA, started=STARTED))
    elif fault == "two_pools":
        (run / "ph.out").write_text(TT.ph_out("1.0E-14", 0.7, vector=GAMMA, started=STARTED, pools=2))
    elif fault == "ph_in":
        (run / "ph.in").write_text((run / "ph.in").read_text().replace("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-15"))
    elif fault == "wrong_q":
        (run / f"{PREFIX}.dyn1").write_text(TC.dyn(TM.VECTORS[1], LD1, ()))
    else:
        bench.state("ld", "FAILED", "03:00:00", "c003n01")
    code, out, _ = bench.run("check")
    assert code == 5 and last(out) == "RESULT: no evidence from zr6ga2ni-q1-ld. The owner decides what follows", out
    assert "(zr6ga2ni-q1-ld): job 3008 " in out and said in out, out
    assert "tr2_ph alone" not in out


def test_a_base_run_with_another_setup_is_printed_and_does_not_stop_the_verdict(bench):
    bench.ended()
    ph_out = bench.base / "run/ph.out"
    ph_out.write_text(ph_out.read_text().replace("Number of MPI processes:                 4",
                                                 "Number of MPI processes:                16"))
    code, out, _ = bench.run("check")
    assert code == 0, out
    assert ("zr6ga2ni-q1-td ('PHONON', '7.6', 4, 4, 1); zr6ga2ni-full-nk4 ('PHONON', '7.6', 16, 4, 1) (they differ; "
            "printed, with no verdict on it)") in out


def test_a_base_ph_out_that_cannot_be_read_at_gamma_is_printed_and_does_not_stop_the_verdict(bench):
    bench.ended()
    (bench.base / "run/ph.out").write_text(TJ.ph_out([TJ.section(TM.VECTORS[1], 18)]))
    code, out, _ = bench.run("check")
    assert code == 0 and last(out).startswith("RESULT: ABOVE 0.5: "), out
    assert "zr6ga2ni-q1-td ('PHONON', '7.6', 4, 4, 1); zr6ga2ni-full-nk4 not read: " in out


def test_modes_adds_the_two_tables_and_the_result_stays_last(bench):
    bench.ended()
    code, out, _ = bench.run("check", "--modes")
    assert code == 0 and last(out).startswith("RESULT: ABOVE 0.5: ")
    assert out.count("zone-centre translations, not counted above") == 2 and out.count(" mode ") >= 2


def test_check_changes_nothing_on_disk(bench):
    bench.ended()
    before = TT.snapshot(bench.work)
    assert bench.run("check", "--modes")[0] == 0
    assert TT.snapshot(bench.work) == before


@pytest.mark.parametrize("arguments, said", [
    (["prepare", "--dry-run"], "--dry-run goes with submit only"),
    (["check", "--dry-run"], "--dry-run goes with submit only"),
    (["submit", "--modes"], "--modes goes with check only"),
    (["check", "--modes", "--dry-run"], "--dry-run goes with submit only"),
    (["nothing"], "invalid choice: 'nothing'"),
])
def test_an_option_given_to_the_wrong_step_is_a_usage_error(bench, arguments, said):
    bench.ended()                          # the run has ended, with the stand-ins on PATH: without its guard,
    before = TT.snapshot(bench.work)       # check would give a verdict
    code, out, err = bench.run(*arguments)
    assert code == 2 and said in err and out == "", (out, err)
    assert TT.snapshot(bench.work) == before


@pytest.mark.parametrize("step", ["prepare", "submit", "check"])
def test_a_folder_that_is_not_there_is_a_usage_error(tmp_path, step):
    missing = tmp_path / "rtsc"
    done = subprocess.run([sys.executable, str(SCRIPT), step, str(missing)], capture_output=True, text=True,
                          preexec_fn=TT.as_at_a_terminal)
    assert done.returncode == 2 and f"{missing} is not a folder" in done.stderr and done.stdout == "", done
    assert not missing.exists()


@pytest.mark.parametrize("step, fault, code, said, result", [
    ("prepare", L.Failed("made up"), 3, "FAILED: made up", None),
    ("submit", L.Failed("made up"), 3, "FAILED: made up", None),
    ("prepare", RuntimeError("made up"), 6, "RuntimeError: made up", None),
    ("check", RuntimeError("made up"), 6, "RuntimeError: made up", "RESULT: this tool failed (traceback above); no verdict"),
    ("submit", KeyboardInterrupt(), 130, "INTERRUPTED. If this was a submit, a .submitting file is left", None),
])
def test_each_way_a_step_can_end_has_its_own_exit_status(tmp_path, monkeypatch, capsys, step, fault, code, said, result):
    def stop(*_):
        raise fault
    monkeypatch.setattr(L.T if step == "submit" else L, step, stop)
    assert L.main([step, str(tmp_path)]) == code
    out, err = capsys.readouterr()
    assert said in err, err
    assert (out.splitlines()[-1] == result) if result else "RESULT" not in out, out


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "importlib", "os", "sys", "traceback", "pathlib"}


def test_the_values_read_again_are_the_ones_check_printed_on_2026_12_19():
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    printed = plan.split("### Steps 1 to 6 as run, and the result: CLOSES, 2026-12-17 to 2026-12-19")[1].split("\n## ")[0]
    for line in ("earlier pair, zr6ga2ni-full-nk4 against zr6ga2ni-q1-a: 24 modes; worst difference 3.0913 cm-1",
                 "moved when the test was tightened, zr6ga2ni-q1-td against zr6ga2ni-full-nk4: worst difference 1.7065 "
                 "cm-1", "tight pair, zr6ga2ni-q1-td against zr6ga2ni-q1-ta: 24 modes; worst difference 0.0466 cm-1"):
        assert line in printed, line
    assert dict(L.PRINTED) == {("base", "a"): "3.0913", ("base", "td"): "1.7065", ("td", "ta"): "0.0466"}


def test_the_loose_gamma_rules_are_the_ones_written_down_before_the_run():
    """The run, its settings, the band and the three results stand in the rules' own sentences of the plan."""
    assert L.N == 1 and L.EARLIER_WORST == "3.0913" and (L.READ_AT, L.BAND) == (0.5, (0.45, 0.55))
    assert L.RUNS == {"ld": ("loose, default mixing, Γ alone", False, "1.0d-14", 0.7, "08:00:00")}
    assert L.T.NODE_TYPE == "cascadelake" and (L.T.TASKS, L.T.POOLS) == ("16", "4") and L.T.TIGHT == "1.0d-18"
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    heading = "## Γ alone at the looser stopping test, 2026-12-19"
    assert plan.count(heading) == 1
    section = plan.split(heading)[1].split("\n## ")[0]
    assert "scripts/hpc/gamma_loose_check.py" in section
    rules_heading = "### The rules, written before the run was submitted"
    assert section.count(rules_heading) == 1
    rules = " ".join(section.split(rules_heading)[1].split("\n### ")[0].split())     # line breaks do not matter
    for needed in (
            "| `zr6ga2ni-q1-ld` | `zr6ga2ni-full-nk4`'s with the recipe's edit for q-point 1 (`recover = .false.`, "
            "`start_q = 1`, `last_q = 1`) | default | `1.0d-14` |",
            "It runs as the chain's `ph` step with 16 MPI processes, 4 pools and one thread for each process, held "
            "to nodes with the feature `cascadelake`, with a time limit of **08:00:00**.",
            "- **The one that is read:** `zr6ga2ni-q1-ld` against `zr6ga2ni-q1-td`, two runs of Γ alone whose `ph.in` "
            "files differ in the `tr2_ph` line alone. Its worst difference, as printed with four decimals, is called X "
            "below.",
            "- **With no limit on it:** `zr6ga2ni-q1-ld` against `zr6ga2ni-full-nk4`",
            "the worst differences must still print as **3.0913 cm⁻¹** (`zr6ga2ni-full-nk4` against `zr6ga2ni-q1-a`), "
            "**1.7065 cm⁻¹** (`zr6ga2ni-full-nk4` against `zr6ga2ni-q1-td`) and **0.0466 cm⁻¹** (`zr6ga2ni-q1-td` "
            "against `zr6ga2ni-q1-ta`).",
            "A result is given only when the run is evidence.",
            "- **ABOVE 0.5:** X above 0.55.",
            "- **BELOW 0.5:** X below 0.45.",
            "- **NEAR 0.5:** X from 0.45 to 0.55, both included.",
            "- **No limit or rule is changed by any of them.**"):
        assert needed in rules, needed
    assert hashlib.sha256(rules.encode("utf-8")).hexdigest() == RULES_SHA256, (
        "the rules subsection of the section of docs/hazel-candidates.md on this run is not the text this test holds "
        "the SHA-256 of. Its item 5 says that no sentence of it changes without a change to this test: put the new "
        "hash in RULES_SHA256 only if the run has not been submitted, and say so in the commit")
    source = SCRIPT.read_text(encoding="utf-8")
    assert hashlib.sha256(source.encode("utf-8")).hexdigest() == SCRIPT_SHA256, (
        "scripts/hpc/gamma_loose_check.py is not the text this test holds the SHA-256 of. Item 5 of its rules says "
        "how it may change: before the run is submitted, in a commit that says so; after that, only to correct a "
        "fault, in a commit that names it. Put the new hash in SCRIPT_SHA256 in that commit")
    for option in ("--limit", "--tol", "--tr2", "--threshold", "--band"):
        assert option not in source
