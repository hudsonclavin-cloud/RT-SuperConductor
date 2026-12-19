"""scripts/hpc/gamma_threshold_check.py: the two runs of the benchmark's Γ that test ph.x's stopping test.

Every test runs the script as the owner will, on folders laid out as on Hazel (tests/test_mixing_check.py builds
them with the benchmark's own inputs: the published benchmark, not a candidate) with a folder for Γ alone under
alpha_mix(1) = 0.3, nmix_ph = 8 added, and with sbatch, scancel and sacct replaced by stubs. The frequencies are
made up, except that the two earlier runs are made to differ by the 3.0913 cm-1 that the script expects of them.
What the script takes from scripts/hpc/threshold_check.py unchanged (its submit, its reading of a run) is tested
in tests/test_threshold_check.py; these tests cover what differs at Γ and that the borrowed code is what runs.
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
import test_join_phonon_q_points as TJ  # noqa: E402
import test_mixing_check as TM  # noqa: E402
import test_threshold_check as TT  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/gamma_threshold_check.py"
_spec = importlib.util.spec_from_file_location("gamma_threshold_check", SCRIPT)
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)
PREFIX, GAMMA = TM.PREFIX, TM.VECTORS[0]
A1 = [61.0, 150.0, 201.5]                               # zr6ga2ni-q1-a's, besides the translations
BASE1 = A1[:-1] + [A1[-1] - 3.0913]                     # zr6ga2ni-full-nk4's: the earlier pair's worst difference
TRANSLATIONS = {"base": (-12.924, -12.924, 13.7694), "a": (-8.8407, -8.8407, 10.5531)}     # as printed 2026-12-14
TD = [60.0, 151.0, 199.0]                               # a tight run
MOVED = {"within": 0.02, "outside": 0.5}
ALPHA = {"td": 0.7, "ta": 0.3}
STARTED = {"td": "17Dec2026 at 20: 1: 2", "ta": "17Dec2026 at 20: 1: 4"}
# SHA-256 of the rules subsection of the Γ section of docs/hazel-candidates.md, with every run of white space made
# one space, and of the text of scripts/hpc/gamma_threshold_check.py. Item 5 of those rules says what they are for.
# Change them only in a commit made before either run is submitted; after that, only in a commit that names the
# fault it corrects.
RULES_SHA256 = "ea60addf28ab558431cc98ebc72ab2dea22b3d905a0902f5fa4c7eba6fb43441"
SCRIPT_SHA256 = "6f1dd30c01ba19fd1ffdb080e69d0d0a5348fc726d4a522aa3ef5651fdf4c9c3"


class Bench(TM.Bench):
    """Hazel after the joins of 2026-12-14: zr6ga2ni-full-nk4 and zr6ga2ni-q1-a differ at Γ by 3.0913 cm-1."""

    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        (self.base / "run" / f"{PREFIX}.dyn1").write_text(TC.dyn(GAMMA, BASE1, TRANSLATIONS["base"]))
        split = TJ.make_split(self.work, self.base, 1, name=TM.M.name("a", 1), prefix=PREFIX)
        self.at_gamma(split, A1, TRANSLATIONS["a"])

    def at_gamma(self, folder, frequencies, translations):
        self.finish(folder, 1, frequencies, pieces=18)
        (folder / "run" / f"{PREFIX}.dyn1").write_text(TC.dyn(GAMMA, frequencies, translations))

    def run(self, step, *extra, scancel_rc=0, shell=None):
        (self.stub / "scancel.rc").write_text(f"{scancel_rc}\n")
        env = {"PATH": f"{self.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "STUB": str(self.stub)}
        env.update(shell or {})
        done = subprocess.run([sys.executable, str(SCRIPT), step, *extra, str(self.work)], capture_output=True,
                              text=True, env=env, preexec_fn=TT.as_at_a_terminal)
        return done.returncode, done.stdout, done.stderr

    def submitted(self):
        assert self.run("prepare")[0] == 0
        code, out, err = self.run("submit")
        assert code == 0, err
        return out, err

    def ids(self, key):
        return TM.M.jobs_in((self.work / f"{G.folder(key)}.ids").read_text())

    def state(self, key, state, elapsed="05:00:00", node="c002n03"):
        (self.stub / f"sacct.{self.ids(key)['ph']}").write_text(f"{state}|{elapsed}|{node}\n")

    def end(self, key, frequencies, state="COMPLETED", translations=(-1.5, -1.5, 2.0), **ph):
        """What the job leaves in a run's folder: ph.x's files, the job's log, and sacct's line for it."""
        folder = self.work / G.folder(key)
        self.at_gamma(folder, frequencies, translations)
        ph.setdefault("vector", GAMMA)
        ph.setdefault("started", STARTED[key])
        (folder / "run/ph.out").write_text(TT.ph_out("1.0E-18", ALPHA[key], **ph))
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{self.ids(key)['ph']}.err").write_text("")
        self.state(key, state)

    def ran(self, tight="within"):
        self.submitted()
        self.end("td", TD)
        self.end("ta", [f + MOVED[tight] for f in TD], translations=(-1.0, -1.0, 1.5))


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def last(out):
    return out.splitlines()[-1]


# --- what runs ------------------------------------------------------------------------------------------------

def test_the_script_runs_threshold_check_unchanged_with_four_names_set():
    assert Path(G.T.__file__) == ROOT / "scripts/hpc/threshold_check.py"
    assert hashlib.sha256(Path(G.T.__file__).read_bytes()).hexdigest() == TT.SCRIPT_SHA256
    assert G.T is not sys.modules.get("threshold_check") and G.T is not TT.T
    assert (G.T.N, G.T.RUNS, G.T.EARLIER_WORST, G.T.wanted_ph_in) == (1, G.RUNS, "3.0913", G.wanted_ph_in)
    assert TT.T.N == 3 and TT.T.EARLIER_WORST == "3.5823" and set(TT.T.RUNS) == {"r", "td", "ta"}
    assert [G.folder(key) for key in ("td", "ta", "a")] == ["zr6ga2ni-q1-td", "zr6ga2ni-q1-ta", "zr6ga2ni-q1-a"]


# --- prepare --------------------------------------------------------------------------------------------------

def test_prepare_makes_the_two_folders_each_with_the_ph_in_of_its_run(bench):
    code, out, err = bench.run("prepare")
    assert code == 0, err
    base = (bench.base / "run/ph.in").read_text()
    recipe = (bench.work / "zr6ga2ni-q1-a/run/ph.in").read_text()
    loose, tight = "tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-18"
    assert base.count(loose) == 1 and recipe.count(loose) == 1
    assert (bench.work / "zr6ga2ni-q1-td/run/ph.in").read_text() == \
        base.replace("recover  = .true.", "recover  = .false.\n    start_q  = 1\n    last_q   = 1").replace(loose, tight)
    assert (bench.work / "zr6ga2ni-q1-ta/run/ph.in").read_text() == recipe.replace(loose, tight)
    assert "alpha_mix" not in (bench.work / "zr6ga2ni-q1-td/run/ph.in").read_text()
    assert out.splitlines() == [
        f"td: made {bench.work / 'zr6ga2ni-q1-td'} (tr2_ph = 1.0d-18, default mixing)",
        f"ta: made {bench.work / 'zr6ga2ni-q1-ta'} (tr2_ph = 1.0d-18, alpha_mix(1) = 0.3, nmix_ph = 8)"]
    made = sorted(path.name for path in bench.work.iterdir() if path.name.startswith("zr6ga2ni-q"))
    assert made == ["zr6ga2ni-q1-a", "zr6ga2ni-q1-ta", "zr6ga2ni-q1-td", "zr6ga2ni-q3-a", "zr6ga2ni-q6-a"]
    for key in ("td", "ta"):
        assert not (bench.work / G.folder(key) / "run/tmp/_ph0").exists()
        TM.M.check_same_ground(bench.base, bench.work / G.folder(key), with_dyn0=False)


@pytest.mark.parametrize("fault, said", [
    ("recipe", "zr6ga2ni-q1-a/run/ph.in is not"),
    ("loose", "holds the line 'tr2_ph   = 1.0d-14' 0 times, not once"),
    ("no_a", "zr6ga2ni-q1-a/run/ph.in is missing"),
    ("smoke", "CHAIN_MODE.txt does not say mode=full"),
    ("no_pp", "zr6ga2ni-full-nk4/pp is missing"),
    ("partial", "zr6ga2ni-q1-ta.partial is left from an attempt that did not finish"),
])
def test_prepare_refuses_and_creates_nothing(bench, fault, said):
    a_ph, base_ph = bench.work / "zr6ga2ni-q1-a/run/ph.in", bench.base / "run/ph.in"
    if fault == "recipe":
        a_ph.write_text(a_ph.read_text().replace("alpha_mix(1) = 0.3", "alpha_mix(1) = 0.2"))
    elif fault == "loose":
        for path in (base_ph, a_ph):
            path.write_text(path.read_text().replace("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-16"))
    elif fault == "smoke":
        (bench.base / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    elif fault == "no_pp":
        shutil.rmtree(bench.base / "pp")
    elif fault == "partial":
        (bench.work / "zr6ga2ni-q1-ta.partial").mkdir()
    else:
        a_ph.unlink()
    before = TT.snapshot(bench.work)
    code, _, err = bench.run("prepare")
    assert code == 1 and said in err, err
    assert TT.snapshot(bench.work) == before


def test_prepare_stops_when_a_ph_in_does_not_read_back_as_written(bench, monkeypatch, capsys):
    real = G.join.text_of

    def text_of(path):                     # a file system that loses the tight line once it is written
        text = real(path)
        if Path(path).name == "ph.in" and ".partial" in str(path) and G.T.TIGHT in text:
            return text.replace(G.T.TIGHT, G.T.LOOSE)
        return text

    monkeypatch.setattr(G.join, "text_of", text_of)
    with pytest.raises(G.Failed, match=r"td: .*zr6ga2ni-q1-td\.partial/run/ph\.in is not what was written"):
        G.prepare(bench.work)
    assert not (bench.work / "zr6ga2ni-q1-td").exists() and (bench.work / "zr6ga2ni-q1-td.partial").is_dir()


def test_prepare_leaves_a_folder_that_exists_alone(bench):
    assert bench.run("prepare")[0] == 0
    before = TT.snapshot(bench.work)
    code, out, _ = bench.run("prepare")
    assert code == 0 and out.count("already exists, left alone") == 2
    assert TT.snapshot(bench.work) == before


# --- submit ---------------------------------------------------------------------------------------------------

def test_a_dry_run_shows_the_two_ph_jobs_and_submits_nothing_and_records_no_job(bench):
    assert bench.run("prepare")[0] == 0
    code, out, err = bench.run("submit", "--dry-run")
    assert code == 0, err
    ph = [line for line in out.splitlines() if line.startswith("sbatch ") and "--job-name=rtsc-zr6ga2ni-ph " in line]
    assert len(ph) == 2
    for line, key in zip(ph, ("td", "ta")):
        assert f"--chdir={bench.work / G.folder(key)}/run " in line
        assert "--time=14:00:00 " in line and "--constraint=cascadelake " in line and "--ntasks=16 " in line
        assert '--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"' in line and "--mem" not in line
    assert f"== td: {bench.work / 'zr6ga2ni-q1-td'}, time limit 14:00:00" in out
    assert bench.log("sbatch") == [] and bench.log("scancel") == []
    assert not list(bench.work.glob("*.ids")) and not list(bench.work.glob("*.submitting"))


def test_submit_sends_each_ph_job_and_cancels_the_three_behind_it(bench):
    out, _ = bench.submitted()
    sent = bench.log("sbatch")
    assert len(sent) == 8 and sum("--job-name=rtsc-zr6ga2ni-ph " in line for line in sent) == 2
    assert all("--constraint=cascadelake" in line for line in sent)
    assert bench.ids("td")["ph"] == "3000" and bench.ids("ta")["ph"] == "3004"
    assert bench.log("scancel") == ["3001 3002 3003", "3005 3006 3007"]
    assert not list(bench.work.glob("*.submitting"))
    assert "td: ph job 3000 submitted" in out and "ta: ph job 3004 submitted" in out
    assert not (bench.work / "zr6ga2ni-q3-r.ids").exists() and not (bench.work / "zr6ga2ni-q1-r").exists()


def test_a_second_submit_sends_nothing(bench):
    bench.submitted()
    code, out, _ = bench.run("submit")
    assert code == 0 and out.count("was submitted already; left alone") == 2 and len(bench.log("sbatch")) == 8


def test_a_marker_left_beside_either_folder_stops_submit(bench):
    assert bench.run("prepare")[0] == 0
    (bench.work / "zr6ga2ni-q1-ta.submitting").write_text("submit began on machine x, process 1, mark 0\n")
    code, _, err = bench.run("submit")
    assert code == 1 and "zr6ga2ni-q1-ta.submitting is left" in err and bench.log("sbatch") == []


# --- check ----------------------------------------------------------------------------------------------------

def test_check_before_submit_cannot_judge(bench):
    assert bench.run("prepare")[0] == 0
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and ".ids is missing" in out


@pytest.mark.parametrize("tight, code, said", [
    ("within", 0, "RESULT: CLOSES: at tr2_ph = 1.0d-18 the two mixings agree at Γ within 0.1 cm-1."),
    ("outside", 4, "RESULT: DOES NOT CLOSE: at tr2_ph = 1.0d-18 the two mixings still differ at Γ by more than 0.1 "
                   "cm-1."),
])
def test_the_two_results(bench, tight, code, said):
    bench.ran(tight)
    got, out, err = bench.run("check")
    assert got == code and last(out).startswith(said), (got, out, err)
    assert last(out).endswith("No limit or rule is changed by this. The owner decides what follows")
    lines = out.splitlines()
    assert lines[0].startswith("tight, default mixing (zr6ga2ni-q1-td): job 3000 COMPLETED after 05:00:00 on c002n03; "
                               "ph.out says ph.x started 17Dec2026 20:1:2; 18 pieces converged in 54 iterations; "
                               "alpha_mix 0.700; highest last |ddv_scf|^2 4.000E-19, asked for 1.000E-18")
    assert lines[1].startswith("tight, 0.3 mixing (zr6ga2ni-q1-ta): job 3004 COMPLETED") and "alpha_mix 0.300" in lines[1]
    assert lines[2] == ("program, version, MPI processes, pools and threads per process: zr6ga2ni-q1-a "
                        "('PHONON', '7.6', 4, 4, 1); zr6ga2ni-full-nk4 ('PHONON', '7.6', 4, 4, 1)")
    assert lines[3] == ("earlier pair, zr6ga2ni-full-nk4 against zr6ga2ni-q1-a: 3 modes; worst difference 3.0913 cm-1 "
                        "(limit 0.1): OUTSIDE")
    assert lines[4] == ("  zone-centre translations in cm-1, printed with no limit on them: first -12.9240, -12.9240, "
                        "13.7694; second -8.8407, -8.8407, 10.5531")
    moved = {"within": "0.0200", "outside": "0.5000"}[tight]
    assert lines[5] == (f"tight pair, zr6ga2ni-q1-td against zr6ga2ni-q1-ta: 3 modes; worst difference {moved} cm-1 "
                        f"(limit 0.1): {'within' if tight == 'within' else 'OUTSIDE'}")
    assert lines[6] == ("  zone-centre translations in cm-1, printed with no limit on them: first -1.5000, -1.5000, "
                        "2.0000; second -1.0000, -1.0000, 1.5000")
    assert lines[7] == ("moved when the test was tightened, zr6ga2ni-q1-td against zr6ga2ni-full-nk4: worst difference "
                        "1.0000 cm-1 (no limit applies)")
    assert lines[8].startswith("  zone-centre translations in cm-1, printed with no limit on them: first -12.9240")
    assert lines[9].startswith("moved when the test was tightened, zr6ga2ni-q1-ta against zr6ga2ni-q1-a: worst "
                               "difference ") and lines[9].endswith(" cm-1 (no limit applies)")
    assert lines[10].startswith("  zone-centre translations in cm-1, printed with no limit on them: first -8.8407")
    assert len(lines) == 12 and "lambda" not in out and "repeat" not in out


@pytest.mark.parametrize("state", ["PENDING", "RUNNING", "COMPLETING"])
def test_check_waits_for_a_job(bench, state):
    bench.ran("outside")
    bench.state("ta", state, "00:10:00", "None assigned")
    code, out, _ = bench.run("check")
    assert code == 3 and last(out) == "RESULT: not yet: zr6ga2ni-q1-ta still queued or running"
    assert f"tight, 0.3 mixing (zr6ga2ni-q1-ta): job 3004 {state} after 00:10:00: waiting" in out
    assert "tight pair" not in out and "moved when the test was tightened, zr6ga2ni-q1-td against" in out


@pytest.mark.parametrize("fault, said", [
    ("worst", "now differ by 3.0912 cm-1 at their worst mode, not by the 3.0913 of 2026-12-14"),
    ("not_gamma", "as its first q-vector, not Γ"),
    ("a_setup", "starts the q-point"),
    ("a_ph_in", "zr6ga2ni-q1-a/run/ph.in is not"),
])
def test_the_two_earlier_runs_must_be_what_they_were(bench, fault, said):
    bench.ran()
    if fault == "worst":
        (bench.base / "run" / f"{PREFIX}.dyn1").write_text(
            TC.dyn(GAMMA, A1[:-1] + [A1[-1] - 3.0912], TRANSLATIONS["base"]))
    elif fault == "not_gamma":
        vectors = [TM.VECTORS[1], GAMMA] + TM.VECTORS[2:]
        (bench.base / "run" / f"{PREFIX}.dyn0").write_text(TJ.dyn0_text(vectors, "   2   2   4"))
    elif fault == "a_setup":
        (bench.work / "zr6ga2ni-q1-a/run/ph.out").write_text(TJ.ph_out([TJ.section(TM.VECTORS[1], 18)]))
    else:
        a_ph = bench.work / "zr6ga2ni-q1-a/run/ph.in"
        a_ph.write_text(a_ph.read_text().replace("alpha_mix(1) = 0.3", "alpha_mix(1) = 0.2"))
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and said in last(out), out


@pytest.mark.parametrize("key, fault, said", [
    ("td", "copied_from_base", "is byte for byte the ph.out of zr6ga2ni-full-nk4"),
    ("ta", "copied_from_a", "is byte for byte the ph.out of zr6ga2ni-q1-a"),
    ("ta", "two_pools", "gives the program, version, MPI processes, pools and threads per process as"),
    ("td", "loose", "gives its convergence threshold as 1.000E-14, not 1.000E-18"),
    ("ta", "default_mixing", "prints alpha_mix as [0.7], not 0.3 alone"),
    ("td", "wrong_q", "is not for the q-vector"),
    ("td", "failed", "the job ended FAILED"),
])
def test_a_run_that_is_not_clean_gives_no_evidence(bench, key, fault, said):
    bench.ran()
    run = bench.work / G.folder(key) / "run"
    if fault == "copied_from_base":
        # The base's own ph.out (a run at 1.0d-14) is refused by run_state on its threshold already; the
        # check of Γ's own is for a base ph.out that run_state would accept, so the two files are made one.
        (bench.base / "run/ph.out").write_bytes((run / "ph.out").read_bytes())
    elif fault == "copied_from_a":
        (run / "ph.out").write_bytes((bench.work / "zr6ga2ni-q1-a/run/ph.out").read_bytes())
    elif fault == "two_pools":
        (run / "ph.out").write_text(TT.ph_out("1.0E-18", ALPHA[key], vector=GAMMA, started=STARTED[key], pools=2))
    elif fault == "loose":
        (run / "ph.out").write_text(TT.ph_out("1.0E-14", ALPHA[key], vector=GAMMA, started=STARTED[key]))
    elif fault == "default_mixing":
        (run / "ph.out").write_text(TT.ph_out("1.0E-18", 0.7, vector=GAMMA, started=STARTED[key]))
    elif fault == "wrong_q":
        (run / f"{PREFIX}.dyn1").write_text(TC.dyn(TM.VECTORS[1], TD, ()))
    else:
        bench.state(key, "FAILED")
    code, out, _ = bench.run("check")
    assert code == 5 and last(out) == f"RESULT: no evidence from {G.folder(key)}. The owner decides what follows", out
    assert f"({G.folder(key)}): job " in out and said in out, out


def test_a_base_run_with_another_setup_is_printed_and_does_not_stop_the_verdict(bench):
    bench.ran()
    ph_out = bench.base / "run/ph.out"
    ph_out.write_text(ph_out.read_text().replace("Number of MPI processes:                 4",
                                                 "Number of MPI processes:                16"))
    code, out, _ = bench.run("check")
    assert code == 0, out
    assert ("zr6ga2ni-q1-a ('PHONON', '7.6', 4, 4, 1); zr6ga2ni-full-nk4 ('PHONON', '7.6', 16, 4, 1) (they differ; "
            "printed, with no verdict on it)") in out


def test_a_base_ph_out_that_cannot_be_read_at_gamma_is_printed_and_does_not_stop_the_verdict(bench):
    bench.ran()
    (bench.base / "run/ph.out").write_text(TJ.ph_out([TJ.section(TM.VECTORS[1], 18)]))
    code, out, _ = bench.run("check")
    assert code == 0 and last(out).startswith("RESULT: CLOSES: "), out
    assert "zr6ga2ni-q1-a ('PHONON', '7.6', 4, 4, 1); zr6ga2ni-full-nk4 not read: " in out
    assert "(they differ; printed, with no verdict on it)" in out


def test_modes_adds_the_three_tables_and_the_result_stays_last(bench):
    bench.ran()
    code, out, _ = bench.run("check", "--modes")
    assert code == 0 and last(out).startswith("RESULT: CLOSES: ")
    assert out.count("zone-centre translations, not counted above") == 3 and out.count(" mode ") >= 3


def test_check_changes_nothing_on_disk(bench):
    bench.ran()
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
    bench.ran()                            # both runs have ended, with the stand-ins on PATH: without its guard,
    before = TT.snapshot(bench.work)       # check would give a verdict
    code, out, err = bench.run(*arguments)
    assert code == 2 and said in err and out == "", (out, err)
    assert TT.snapshot(bench.work) == before


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "importlib", "os", "sys", "traceback", "pathlib"}


def test_the_gamma_rules_are_the_ones_written_down_before_the_runs():
    """The runs, their settings, the limits and the two results stand in the rules' own sentences of the plan."""
    assert G.N == 1 and G.EARLIER_WORST == "3.0913" and G.compare.FREQUENCY_LIMIT_CM1 == 0.1
    assert G.RUNS == {"td": ("tight, default mixing", False, "1.0d-18", 0.7, "14:00:00"),
                      "ta": ("tight, 0.3 mixing", True, "1.0d-18", 0.3, "14:00:00")}
    assert G.T.NODE_TYPE == "cascadelake" and (G.T.TASKS, G.T.POOLS) == ("16", "4") and G.T.LOOSE == "1.0d-14"
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    heading = "## Stopping-test runs of Γ, 2026-12-17"
    assert plan.count(heading) == 1
    section = plan.split(heading)[1].split("\n## ")[0]
    assert "scripts/hpc/gamma_threshold_check.py" in section
    rules_heading = "### The rules, written before either run was submitted"
    assert section.count(rules_heading) == 1
    rules = " ".join(section.split(rules_heading)[1].split("\n### ")[0].split())     # line breaks do not matter
    for needed in (
            "| `zr6ga2ni-q1-td` | `zr6ga2ni-full-nk4`'s with the recipe's edit for q-point 1 (`recover = .false.`, "
            "`start_q = 1`, `last_q = 1`) and its `tr2_ph` line changed | default | `1.0d-18` |",
            "| `zr6ga2ni-q1-ta` | `zr6ga2ni-q1-a`'s with its `tr2_ph` line changed | `alpha_mix(1) = 0.3`, "
            "`nmix_ph = 8` | `1.0d-18` |",
            "Each runs as the chain's `ph` step with 16 MPI processes, 4 pools and one thread for each process, held "
            "to nodes with the feature `cascadelake`, with a time limit of **14:00:00**.",
            "within **0.1 cm⁻¹** is within, and a difference equal to the limit counts as within it.",
            "- **The tight pair:** `zr6ga2ni-q1-td` against `zr6ga2ni-q1-ta`.",
            "- **With no limit on them:** `zr6ga2ni-q1-td` against `zr6ga2ni-full-nk4`, and `zr6ga2ni-q1-ta` against "
            "`zr6ga2ni-q1-a`: how far each mixing moved when the test was tightened.",
            "Unless their worst difference still prints as **3.0913 cm⁻¹**, nothing is judged.",
            "A result is given only when both runs are evidence.",
            "- **CLOSES:** the tight pair is within the limit.",
            "- **DOES NOT CLOSE:** the tight pair is outside the limit.",
            "- **No limit or rule is changed by either.**"):
        assert needed in rules, needed
    assert hashlib.sha256(rules.encode("utf-8")).hexdigest() == RULES_SHA256, (
        "the rules subsection of the Γ section of docs/hazel-candidates.md is not the text this test holds the "
        "SHA-256 of. Its item 5 says that no sentence of it changes without a change to this test: put the new hash in "
        "RULES_SHA256 only if neither run has been submitted, and say so in the commit")
    source = SCRIPT.read_text(encoding="utf-8")
    assert hashlib.sha256(source.encode("utf-8")).hexdigest() == SCRIPT_SHA256, (
        "scripts/hpc/gamma_threshold_check.py is not the text this test holds the SHA-256 of. Item 5 of the Γ rules "
        "says how it may change: before either run is submitted, in a commit that says so; after that, only to "
        "correct a fault, in a commit that names it. Put the new hash in SCRIPT_SHA256 in that commit")
    for option in ("--limit", "--tol", "--tr2", "--threshold"):
        assert option not in source
