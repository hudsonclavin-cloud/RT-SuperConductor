"""The eight-compound calibration panel: the rule's reader, the launcher and the packages (docs/calibration-panel.md)."""
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import calibration_open as O  # noqa: E402
import calibration_read as C  # noqa: E402
from check_hazel_privacy import blocked_path  # noqa: E402

PACKAGES = ROOT / "data/benchmarks/calibration"
SEND = ROOT / "scripts/hpc/send_calibration.sh"
DOC = (ROOT / "docs/calibration-panel.md").read_text(encoding="utf-8")


def write(folder: Path, name: str, lam: float, changes: dict | None = None) -> None:
    run = folder / name / "run"
    run.mkdir(parents=True, exist_ok=True)
    (run / f"{name}.dyn0").write_text("  4 4 4\n  8\n", encoding="utf-8")
    report = {"name": name, "mode": "full", "q_point_files": 8, "lowest_frequency_cm1": 40.0,
              "quantum_espresso": {"all_finished": True}, "coupling_fit_mesh": {"matches": True},
              "headline": {"broadening_ry": 0.02, "lambda": lam, "omega_log_k": 100.0, "tc_allen_dynes_k_mu_0.13": 3.0}}
    for key, value in (changes or {}).items():
        place = report
        *path, last = key.split("__")
        for step in path:
            place = place[step]
        place[last] = value
    (run / "report.json").write_text(json.dumps(report), encoding="utf-8")


def panel(folder: Path, factors, **changes) -> None:
    for (name, ref), factor in zip(C.published().items(), factors):
        write(folder, name, ref["lambda"] * factor, {"headline__omega_log_k": ref["omega_log_k"], **changes.get(name, {})})


def test_a_steady_factor_is_consistent_whatever_its_size(tmp_path, capsys):
    panel(tmp_path, [1.3] * 8)
    assert C.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "ours is 1.300 times theirs" in out and "lambda: spread 0.000" in out and "RESULT: CONSISTENT" in out


@pytest.mark.parametrize("sd,consistent", [(0.149, True), (0.151, False)])
def test_the_spread_limit_is_on_the_sample_standard_deviation(tmp_path, sd, consistent):
    step = sd / math.sqrt(8 / 7)                      # four up and four down by this give that sample SD
    panel(tmp_path, [math.exp(step), math.exp(-step)] * 4)
    assert C.main([str(tmp_path)]) == (0 if consistent else 1)


@pytest.mark.parametrize("off,consistent", [(0.34, True), (0.35, False)])
def test_one_compound_far_from_the_rest_fails_the_panel(tmp_path, off, consistent):
    panel(tmp_path, [math.exp(off)] + [1.0] * 7)      # its distance from the average is 7/8 of off; the SD stays below 0.15
    assert C.main([str(tmp_path)]) == (0 if consistent else 1)


@pytest.mark.parametrize("sd,consistent", [(0.149, True), (0.151, False)])
def test_wlog_has_the_same_spread_limit(tmp_path, sd, consistent):
    step = sd / math.sqrt(8 / 7)
    panel(tmp_path, [1.2] * 8, **{name: {"headline__omega_log_k": ref["omega_log_k"] * math.exp(step * (-1) ** i)}
                                  for i, (name, ref) in enumerate(C.published().items())})
    assert C.main([str(tmp_path)]) == (0 if consistent else 1)


@pytest.mark.parametrize("lowest,consistent", [(-5.0, True), (-5.1, False)])
def test_one_unstable_compound_fails_the_panel(tmp_path, capsys, lowest, consistent):
    panel(tmp_path, [1.1] * 8, ysn3={"lowest_frequency_cm1": lowest})
    assert C.main([str(tmp_path)]) == (0 if consistent else 1)
    assert ("UNSTABLE" in capsys.readouterr().out) is not consistent


@pytest.mark.parametrize("lowest,code", [(-60.0, 1), (40.0, 0)])
def test_a_run_cut_off_before_its_report_still_shows_an_unstable_mode(tmp_path, capsys, lowest, code):
    panel(tmp_path, [1.1] * 8)
    run = tmp_path / "ysn3/run"
    (run / "report.json").unlink()
    (run.parent / "CHAIN_MODE.txt").write_text("mode=full\n", encoding="utf-8")
    (run / "ysn3.dyn2").write_text(f"     freq (    1) =       1.0 [THz] = {lowest:12.6f} [cm-1]\n"
                                   " ( 0.9 0.0 0.0 0.0 0.0 0.0 )\n ( -0.4 0.0 0.0 0.0 0.0 0.0 )\n", encoding="utf-8")
    assert C.main([str(tmp_path), "--final"]) == code
    out = capsys.readouterr().out
    assert ("UNSTABLE" if code else "q-points are missing") in out


@pytest.mark.parametrize("more", [{"headline": None}, {"headline__broadening_ry": 0.015}, {"q_point_files": 7},
                                  {"quantum_espresso__all_finished": False}])
def test_an_unstable_compound_is_not_excused_by_a_missing_lambda(tmp_path, more):
    panel(tmp_path, [1.1] * 8, ysn3={"lowest_frequency_cm1": -60.0, **more})
    assert C.main([str(tmp_path)]) == C.main([str(tmp_path), "--final"]) == 1


@pytest.mark.parametrize("change,why", [
    ({"mode": "smoke"}, "not a full run"), ({"q_point_files": 7}, "q-points are missing"),
    ({"quantum_espresso__all_finished": False}, "did not finish"), ({"coupling_fit_mesh__matches": None}, "not confirmed"),
    ({"coupling_fit_mesh__matches": False}, "not confirmed"), ({"headline": None}, "no lambda"), ({"headline__lambda": -0.4}, "no lambda"), ({"headline__omega_log_k": 0}, "no lambda"),
    ({"lowest_frequency_cm1": None}, "no lambda"), ({"headline__broadening_ry": 0.025}, "0.020 Ry"),
    ({"name": "zr6ga2ni"}, "another compound"), ({"quantum_espresso": {}}, "could not be read")])
def test_a_report_that_cannot_count_holds_the_verdict_back(tmp_path, capsys, change, why):
    panel(tmp_path, [1.1] * 8, ysn3=change)
    assert C.main([str(tmp_path)]) == 3
    out = capsys.readouterr().out
    assert why in out and "RESULT: not yet (1 of 8" in out
    assert "1.10" not in out and "times theirs" not in out               # no number before the stop condition is met
    assert C.main([str(tmp_path), "--final"]) == 0                       # seven values are enough once it is final
    panel(tmp_path, [1.1] * 8, ysn3=change, zrs=change)
    assert C.main([str(tmp_path), "--final"]) == 1                       # six are not


def test_missing_runs_give_no_verdict_and_then_fail_when_final(tmp_path, capsys):
    assert C.main([str(tmp_path)]) == 3
    assert C.main([str(tmp_path), "--final"]) == 1
    assert "give a value (0)" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [[], ["--final"], ["nowhere"], ["a", "b"], ["--finall"]])
def test_wrong_use_is_a_usage_error(argv, capsys):
    assert C.main(argv) == 2 and "usage" in capsys.readouterr().err


def candidates(folder: Path, lam: float = 0.9, omega: float = 150.0, **changes) -> Path:
    """Two runs with made-up numbers. No real result of either compound was known when this was written."""
    for name in O.COVERED:
        tc = O.allen_dynes(lam, omega, 0.13)
        write(folder, name, lam, {"headline__omega_log_k": omega, "headline__tc_allen_dynes_k_mu_0.13": tc, **changes.get(name, {})})
    return folder


def test_the_candidates_stay_closed_unless_the_panel_passes_and_both_can_be_read(tmp_path, capsys):
    sweep = candidates(tmp_path / "sweep")
    good, bad = tmp_path / "good", tmp_path / "bad"
    panel(good, [1.2] * 8)
    panel(bad, [1.2] * 7 + [3.0])
    (tmp_path / "empty").mkdir()
    assert O.main([str(tmp_path / "empty"), str(sweep)]) == 3 and O.main([str(bad), str(sweep)]) == 1
    assert O.main([str(good), str(tmp_path / "empty")]) == 3
    (sweep / "sbte2/run/report.json").unlink()
    assert O.main([str(good), str(sweep)]) == 3
    out = capsys.readouterr().out
    assert out.count("stay closed") == 4 and "PRIVATE" not in out and "LiGaIr" not in out and "0.900" not in out
    candidates(sweep)
    assert O.main([str(good), str(sweep)]) == 0
    out = capsys.readouterr().out
    assert all(f"{formula}: PASSES" in out for formula in O.COVERED.values()) and out.count("provisional") == 1
    assert out.count(f"corrected: lambda {0.9 / 1.2:.3f} (x/ 1.00)") == 2       # made-up inputs of this test, not a result


def test_the_correction_is_the_one_the_document_states():
    ratios = [1.1, 1.3, 1.2, 1.25, 1.15, 1.2, 1.3, 1.1]
    logs = [math.log(r) for r in ratios]
    mean = sum(logs) / 8
    sd = math.sqrt(sum((x - mean) ** 2 for x in logs) / 7)
    factor, width = O.correction(ratios)
    assert factor == pytest.approx(math.exp(mean)) and width == pytest.approx(math.exp(1.895 * sd * math.sqrt(1 + 1 / 8)))
    assert O.correction(ratios[:7])[1] > 1 and "(1.895 for n = 8)" in DOC and "0.60 to 1.13" in DOC


@pytest.mark.parametrize("run,lam,omega,verdict", [
    ({"lambda": 0.9, "omega_log_k": 150.0}, (1.2, 1.0), (0.9, 1.0), "PASSES"),
    ({"lambda": 0.9, "omega_log_k": 150.0}, (1.2, 1.6), (0.9, 1.0), "NEAR THE LINE"),      # only the low end is below 2 K
    ({"lambda": 0.61, "omega_log_k": 70.0}, (0.7, 1.0), (1.0, 1.0), "FAILS: Tc below 2 K by its own"),          # its own Tc is too low, the corrected not
    ({"lambda": 0.9, "omega_log_k": 60.0}, (1.4, 1.0), (1.0, 1.0), "FAILS: Tc below 2 K by the corrected"),           # the corrected Tc is too low, its own not
    ({"lambda": 0.5, "omega_log_k": 70.0}, (1.2, 1.0), (1.0, 1.0), "FAILS: Tc below 2 K by its own"),   # and out of range
    ({"lambda": 1.5, "omega_log_k": 150.0}, (1.2, 1.0), (1.0, 1.0), "NOT COVERED"),
    ({"lambda": 0.65, "omega_log_k": 150.0}, (1.2, 1.0), (1.0, 1.0), "NOT COVERED")])
def test_each_verdict(run, lam, omega, verdict):
    run = {"state": "ok", "lowest": 20.0, "tc_k": O.allen_dynes(run["lambda"], run["omega_log_k"], 0.13), **run}
    text, got = O.judge(run, lam, omega)
    assert text.startswith(verdict)
    assert got["tc_low_k"] <= got["tc_k"] <= got["tc_high_k"]
    assert O.judge({"state": "unstable", "lowest": -6.0}, lam, omega)[0].startswith("FAILS: a mode")


def test_the_document_states_the_rule_the_script_applies():
    assert f"At least {C.MIN_VALUES} of the 8 compounds" in DOC and DOC.count(f"ln(ratio) is at most {C.MAX_SD}.") == 2
    assert f"more than {C.MAX_OFF:.2f} from the average" in DOC
    for name, ref in C.published().items():
        row = next(line for line in DOC.splitlines() if line.startswith(f"| {C.PANEL[name]} |")).split("|")
        assert [float(x) for x in row[4:7]] == [round(ref["lambda"], 3), round(ref["omega_log_k"]), round(ref["tc_k"], 1)]


@pytest.mark.parametrize("name", sorted(C.PANEL))
def test_each_package_has_the_sweep_s_settings_and_its_own_pseudopotentials(name):
    package = PACKAGES / name
    meta = json.loads((package / "package.json").read_text(encoding="utf-8"))
    start = json.loads((PACKAGES / "start-structures.json").read_text(encoding="utf-8"))[meta["mp_id"]]
    assert meta["formula"] == C.PANEL[name] == start["formula"] and meta["atoms"] == len(start["sites"])
    ph = (package / "run/ph.in").read_text(encoding="utf-8")
    assert re.findall(r"^ *(tr2_ph|alpha_mix\(1\)|nmix_ph) *= *(\S+)$", ph, re.M) == [
        ("tr2_ph", "1.0d-18"), ("alpha_mix(1)", "0.3"), ("nmix_ph", "8")]
    scf, fit = ((package / "run" / f).read_text(encoding="utf-8") for f in ("scf.in", "scf_fit.in"))
    assert "la2F" not in scf and "la2F        = .true." in fit and "ecutwfc     = 90" in scf and "degauss     = 0.02" in scf
    assert meta["fit_k_mesh"] == [2 * k for k in meta["k_mesh"]]
    files = set(re.findall(r"\S+_ONCV_PBE_sr\.upf", scf))
    assert files == set(meta["pseudopotential_sha256"])
    for file, digest in meta["pseudopotential_sha256"].items():
        assert hashlib.sha256((PACKAGES / "pp" / file).read_bytes()).hexdigest() == digest


@pytest.fixture
def bench(tmp_path):
    """Stand-ins for the programs; sbatch writes its arguments to a file and prints a job number."""
    tools = tmp_path / "bin"
    tools.mkdir()
    for tool in ("pw.x", "ph.x", "q2r.x", "matdyn.x", "mpirun"):
        (tools / tool).write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
    (tools / "sbatch").write_text('#!/bin/bash\n[ -e "$0.refuse" ] && { echo "sbatch: error: refused" >&2; exit 1; }\n'
                                  'echo "$*" >> "$0.log"\nwc -l < "$0.log"\n', encoding="utf-8")
    (tools / "scancel").write_text('#!/bin/bash\necho "$*" >> "$0.log"\n', encoding="utf-8")
    (tools / "sacct").write_text('#!/bin/bash\n[ -e "$0.state" ] && echo "   $(cat "$0.state")   "\n', encoding="utf-8")
    for tool in tools.iterdir():
        tool.chmod(0o755)

    def run(*args, **env):
        return subprocess.run(["bash", str(SEND), *map(str, args)], capture_output=True, text=True, timeout=300,
                              env={"PATH": f"{tools}:{os.environ['PATH']}", "HOME": str(tmp_path / "home"), **env})
    run.log = tools / "sbatch.log"
    run.refuse = tools / "sbatch.refuse"
    return run


def test_without_go_nothing_is_sent(bench, tmp_path):
    out = bench(tmp_path / "cal")
    assert out.returncode == 0, out.stdout + out.stderr
    assert out.stdout.count("ready, 6 jobs") == 8 and "all fine" in out.stdout and not bench.log.exists()
    assert [p.name for p in (tmp_path / "cal").iterdir()] == ["ids"]


def test_go_sends_six_jobs_each_once_with_the_sweep_s_settings_whatever_the_shell_holds(bench, tmp_path):
    out = bench(tmp_path / "cal", "go", START_AT="ph", NK="1", PH_TIME="00:10:00", CHAIN_MODE="smoke", MEM="1G", DRY_RUN="1",
                CONSTRAINT="haswell", SBATCH_TIMELIMIT="5")
    assert out.returncode == 0, out.stdout + out.stderr
    jobs = bench.log.read_text(encoding="utf-8").splitlines()
    assert len(jobs) == 48 and all("--constraint=cascadelake" in job and "--mem" not in job for job in jobs)
    phonons = [job for job in jobs if "-ph " in job]
    assert len(phonons) == 8 and all("--time=96:00:00" in job and "mpirun -np 16 ph.x -nk 4" in job for job in phonons)
    assert (tmp_path / "cal/zrs/CHAIN_MODE.txt").read_text(encoding="utf-8").startswith("mode=full")
    again = bench(tmp_path / "cal", "go")
    assert again.returncode == 0 and again.stdout.count("sent before, 6 of 6 jobs") == 8
    assert len(bench.log.read_text(encoding="utf-8").splitlines()) == 48


def test_a_refused_job_is_reported_and_not_called_fine(bench, tmp_path):
    bench.refuse.touch()
    out = bench(tmp_path / "cal", "go")
    assert out.returncode == 1 and "refused" in out.stdout and "all fine" not in out.stdout
    bench.refuse.unlink()
    again = bench(tmp_path / "cal", "go")
    assert again.returncode == 1 and "sent before, 0 of 6 jobs" in again.stdout and not bench.log.exists()


def test_two_sends_at_once_send_each_compound_once(bench, tmp_path):
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(r.returncode for r in pool.map(lambda _: bench(tmp_path / "cal", "go"), range(2)))
    jobs = bench.log.read_text(encoding="utf-8").splitlines()
    assert len(jobs) == 48 and codes in ([0, 0], [0, 2])            # [0, 0]: the second began after the first had ended
    assert not (tmp_path / "cal/sending").exists()


def test_resume_goes_on_once_and_only_with_a_phonon_job_that_ended_early(bench, tmp_path):
    cal, tools = tmp_path / "cal", bench.log.parent
    assert bench(cal, "resume", "zrs").returncode == 1                    # nothing sent yet
    assert bench(cal, "go").returncode == 0
    run = cal / "zrs/run"
    (run / "tmp").mkdir()
    (run / "tmp/zrs.a2Fsave").write_text("1 1 0.1 0 0 0 1.0 24 24 16\n", encoding="utf-8")
    (tools / "sacct.state").write_text("CANCELLED by 1", encoding="utf-8")
    out = bench(cal, "resume", "zrs")
    assert out.returncode == 1 and "never began" in out.stderr            # the ground state failed, so ph was never run
    (run / "scf.out").write_text("JOB DONE.", encoding="utf-8")
    (run / "ph.out").write_text("first part", encoding="utf-8")
    for state in ("", "RUNNING", "PENDING"):
        (tools / "sacct.state").write_text(state, encoding="utf-8")
        out = bench(cal, "resume", "zrs")
        assert out.returncode == 1 and "ended early" in out.stderr and not (tools / "scancel.log").exists()
    (tools / "sacct.state").write_text("COMPLETED", encoding="utf-8")
    (run / "ph.out").write_text("JOB DONE.", encoding="utf-8")
    assert bench(cal, "resume", "zrs").returncode == 1 and not (tools / "scancel.log").exists()
    (run / "ph.out").write_text("first part", encoding="utf-8")           # ended without an error and without finishing
    before = bench.log.read_text(encoding="utf-8").splitlines()
    sent = dict(re.findall(r"^(\S+) (\d+)$", (cal / "ids/zrs").read_text(encoding="utf-8"), re.M))
    out = bench(cal, "resume", "zrs", PH_TIME="00:10:00", CHAIN_MODE="smoke")
    assert out.returncode == 0, out.stdout + out.stderr
    new = bench.log.read_text(encoding="utf-8").splitlines()[len(before):]
    assert [re.search(r"rtsc-zrs-(\S+)", job).group(1) for job in new] == ["ph", "q2r", "matdyn", "report"]
    assert "--time=96:00:00" in new[0] and "--constraint=cascadelake" in new[0] and "--dependency" not in new[0]
    assert (tools / "scancel.log").read_text(encoding="utf-8").split() == [sent[x] for x in ("q2r", "matdyn", "report")]
    assert (run / "ph.out.first").read_text(encoding="utf-8") == "first part"
    assert bench(cal, "resume", "zrs").returncode == 1 and len(bench.log.read_text(encoding="utf-8").splitlines()) == len(before) + 4


def test_a_send_that_was_cut_off_blocks_the_next(bench, tmp_path):
    (tmp_path / "cal/sending").mkdir(parents=True)
    out = bench(tmp_path / "cal", "go")
    assert out.returncode == 2 and "cut off" in out.stderr and not bench.log.exists()
    assert (tmp_path / "cal/sending").exists() and bench(tmp_path / "cal").returncode == 0


def test_result_files_are_refused_and_ignored_and_inputs_are_not():
    home = "data/benchmarks/calibration/"
    results = [home + x for x in ("ysn3/report.json", "ysn3/run/report.json", "ysn3/run/scf.out", "ysn3/run.tgz", "results.json",
                                  "ysn3/run/tmp/a.xml", "pp/notes.txt")]
    inputs = [home + x for x in ("ysn3/package.json", "ysn3/chain.conf", "ysn3/smoke-edits.tsv", "ysn3/run/ph.in", "ysn3/ysn3.cif",
                                 "pp/Y_ONCV_PBE_sr.upf", "start-structures.json")]
    assert all(blocked_path(p) for p in results) and not any(blocked_path(p) for p in inputs)
    ignored = subprocess.run(["git", "check-ignore", "--no-index", *results, *inputs], cwd=ROOT, capture_output=True, text=True)
    if ignored.returncode == 128:
        pytest.skip("not a git work tree")
    assert set(ignored.stdout.split()) == set(results) - {home + "results.json"}


def test_the_covered_candidates_have_the_panel_s_mesh_spacing():
    """A run on a coarser mesh is not vouched for by the panel (docs/calibration-panel.md)."""
    def spacing(package: Path) -> float:
        text = (package / "run/scf.in").read_text(encoding="utf-8")
        lines = text.split("CELL_PARAMETERS", 1)[1].splitlines()[1:4]
        cell = [[float(x) for x in line.split()] for line in lines]
        mesh = [int(x) for x in re.search(r"K_POINTS automatic\n\s*(\d+) (\d+) (\d+)", text).groups()]
        cross = [[a[(i + 1) % 3] * b[(i + 2) % 3] - a[(i + 2) % 3] * b[(i + 1) % 3] for i in range(3)]
                 for a, b in ((cell[1], cell[2]), (cell[2], cell[0]), (cell[0], cell[1]))]
        volume = sum(x * y for x, y in zip(cell[0], cross[0]))
        return max(2 * math.pi * math.hypot(*c) / volume / n for c, n in zip(cross, mesh))
    candidates = ROOT / "data/benchmarks/candidates"
    assert all(round(spacing(PACKAGES / name), 2) <= 0.15 for name in C.PANEL)
    assert all(round(spacing(candidates / name), 2) <= 0.15 for name in ("ligair", "sbte2", "zr6ga2ni"))
    assert all(round(spacing(candidates / name), 2) >= 0.18 for name in ("namgpb2", "limgpb2", "csir2p2"))


@pytest.mark.parametrize("args", [(), ("relative/folder",), ("/tmp/x", "gooo"), ("/tmp/x", "resume"), ("/tmp/x", "resume", "kinh3"),
                                  ("/tmp/x", "go", "zrs"), (ROOT / "runs-here", "go")])
def test_the_launcher_refuses_wrong_use(bench, args):
    out = bench(*args)
    assert out.returncode == 2 and not bench.log.exists() and not (ROOT / "runs-here").exists()
