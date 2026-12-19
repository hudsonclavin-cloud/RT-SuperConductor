"""scripts/hpc/threshold_check.py: the three runs of the benchmark's q-point 3 that test ph.x's stopping test.

Every test runs the script as the owner will, on folders laid out as on Hazel after the reruns of 2026-12-14
(tests/test_mixing_check.py builds them, with the benchmark's own inputs: the published benchmark, not a
candidate), with sbatch, scancel and sacct replaced by stubs. The frequencies are made up, except that the two
earlier runs are made to differ by the 3.5823 cm-1 that the script expects of them.
"""
import ast
import hashlib
import importlib.util
import os
import re
import shutil
import signal as signals
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import join_phonon_q_points as J  # noqa: E402
import test_compare_phonon_runs as TC  # noqa: E402
import test_join_phonon_q_points as TJ  # noqa: E402
import test_mixing_check as TM  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/threshold_check.py"
_spec = importlib.util.spec_from_file_location("threshold_check", SCRIPT)    # scripts/hpc is not put on sys.path
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
PREFIX, VECTORS, PIECES = TM.PREFIX, TM.VECTORS, TM.PIECES[3]
A3 = TM.FREQUENCIES[3]                                  # zr6ga2ni-q3-a's
D3 = A3[:-1] + [A3[-1] - 3.5823]                        # zr6ga2ni-q3-d's: the earlier pair's worst difference
TD = [60.0, 71.0, 91.0, 117.0, 151.0, 199.0]            # a tight run
MOVED = {"within": 0.02, "outside": 0.5}
KEYS = ("r", "td", "ta")
JOBS = {"r": "3008", "td": "3012", "ta": "3016"}         # mixing_check.py's two reruns took 3000 to 3007
TR2 = {"r": "1.0E-14", "td": "1.0E-18", "ta": "1.0E-18"}
ALPHA = {"r": 0.7, "td": 0.7, "ta": 0.3}
STARTED = {"r": "15Dec2026 at 21: 3: 5", "td": "15Dec2026 at 21: 3: 7", "ta": "15Dec2026 at 21: 3: 9"}
# SHA-256 of the rules subsection of docs/hazel-candidates.md, with every run of white space made one space.
# Its item 5 says what this is for. Change it only in a commit made before any of the three runs is submitted.
RULES_SHA256 = "b8b31e3a677330faa43cd648a2b20e1d7c249da508f67ce507f342afbddd33b2"
# SHA-256 of the text of scripts/hpc/threshold_check.py (item 5 again). Before any of the three runs is submitted
# it may change in a commit that says so; after that, only in a commit that names the fault it corrects.
SCRIPT_SHA256 = "66f6704bbf516dc5875963b5bf31d823c5be3f87652d5f845daa6fb54e476e5f"


def ph_out(tr2, alpha, pieces=PIECES, last=None, kept=0, starts=1, processes=4, vector=VECTORS[2], threads=1,
           started="14Dec2026 at 17:38:55", pools=4, last_of_first=None):
    """A ph.out of q-point 3 alone in the lines ph.x 7.6 writes (tests/fixtures/phonon/al.split-q5.ph.out)."""
    last = float(tr2) * 0.4 if last is None else last
    lines = ["", "     Calculation of q = {:12.7f}{:12.7f}{:12.7f}".format(*vector), "",
             f"     convergence threshold     =      {tr2}", "",
             "     G cutoff =  117.9721  (   1363 G-vectors)     FFT grid: ( 15, 15, 15)", "",
             f"     There are {pieces:4d} irreducible representations", ""]
    for n in range(1, pieces + 1):
        lines += [f"     Representation {n:5d}      1 modes -  {'Done' if n <= kept else 'To be done'}", ""]
    for n in range(kept + 1, pieces + 1):
        lines += [f"     Representation # {n:3d} mode # {n:3d}", "", "     Self-consistent Calculation", ""]
        ends_at = last_of_first if last_of_first is not None and n == kept + 1 else last
        for i, error in enumerate((2.4e-7, 6.4e-11, ends_at), start=1):
            lines += [f"      iter # {i:3d} total cpu time :  {100.0 * n + 10.0 * i:8.1f} secs   av.it.:   5.0",
                      f"      thresh= 1.000E-02 alpha_mix =  {alpha:.3f} |ddv_scf|^2 =  {error:.3E}", ""]
        lines += ["     End of self-consistent calculation", "", "     Convergence has been achieved ", ""]
    text = TJ.ph_out(["\n".join(lines)], processes=processes, pools=pools)
    assert text.count("12Dec2026 at  1: 2: 3") == 1 and text.count("Threads/MPI process:                     1") == 1
    text = text.replace("12Dec2026 at  1: 2: 3", started)                  # each run prints its own start time
    text = text.replace("Threads/MPI process:                     1", f"Threads/MPI process:                     {threads}")
    return text if starts == 1 else text + "\n     Program PHONON v.7.6 starts on 13Dec2026 at  4: 5: 6 \n"


def as_at_a_terminal():
    """A test run started detached inherits the interrupt signal ignored, and Python then installs no handler for
    it, so a Ctrl-C sent to the script would do nothing. At the owner's terminal the signal is not ignored."""
    signals.signal(signals.SIGINT, signals.SIG_DFL)


class Bench(TM.Bench):
    """Hazel after the default-mixing reruns of 2026-12-14: zr6ga2ni-q3-a and zr6ga2ni-q3-d differ by 3.5823 cm-1."""

    def __init__(self, tmp_path):
        super().__init__(tmp_path)
        assert TM.Bench.run(self, "prepare")[0] == 0 and TM.Bench.run(self, "submit")[0] == 0
        self.finish(self.work / T.folder("d"), 3, D3)
        assert self.sbatch_lines() == 8

    def sbatch_lines(self):
        return len(self.log("sbatch"))

    def run(self, step, *extra, scancel_rc=0, shell=None):
        (self.stub / "scancel.rc").write_text(f"{scancel_rc}\n")
        env = {"PATH": f"{self.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home), "STUB": str(self.stub)}
        env.update(shell or {})
        done = subprocess.run([sys.executable, str(SCRIPT), step, *extra, str(self.work)], capture_output=True,
                              text=True, env=env, preexec_fn=as_at_a_terminal)
        return done.returncode, done.stdout, done.stderr

    def submitted(self):
        assert self.run("prepare")[0] == 0
        code, out, err = self.run("submit")
        assert code == 0, err
        return out, err

    def ids(self, key):
        return T.mixing.jobs_in((self.work / f"{T.folder(key)}.ids").read_text())

    def state(self, key, state, elapsed="03:05:00", node="c026n02"):
        (self.stub / f"sacct.{self.ids(key)['ph']}").write_text(f"{state}|{elapsed}|{node}\n")

    def end(self, key, frequencies, state="COMPLETED", **ph):
        """What the job leaves in a run's folder: ph.x's files, the job's log, and sacct's line for it."""
        folder = self.work / T.folder(key)
        self.finish(folder, 3, frequencies)
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], **dict({"started": STARTED[key]}, **ph)))
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{self.ids(key)['ph']}.err").write_text("")
        self.state(key, state)

    def interrupt_at(self, job, signal, wait_for="", chain=False):
        """The stand-in for sbatch, having taken this job, signals threshold_check.py (as Ctrl-C or a dropped login
        would) or, with chain, every process of the chain script that called it and not threshold_check.py."""
        stub = self.stub / "sbatch"
        body = stub.read_text()
        assert body.startswith("#!/bin/bash\n")
        wait = f'for i in $(seq 100); do [ -e "{wait_for}" ] && break; sleep 0.1; done; ' if wait_for else ""
        hit = "submit_phonon_chain.sh" if chain else "threshold_check.py"
        stub.write_text("#!/bin/bash\n"
                        'n0=$(cat "$STUB/next" 2>/dev/null || echo 3000)\n'
                        f'if [ "$n0" = {job} ] && [ ! -e "$STUB/once" ]; then touch "$STUB/once"; '
                        'echo $((n0 + 1)) > "$STUB/next"; printf "%s\\n" "$*" >> "$STUB/sbatch.log"; ' + wait +
                        'sig=; p=$PPID; while [ "$p" -gt 1 ]; do c=$(tr "\\0" " " < /proc/$p/cmdline); '
                        'up=$(awk \'{print $4}\' /proc/$p/stat); '       # read before the signal: the process may go
                        f'case "$c" in *{hit}*) kill -{signal} $p; sig="$sig $p";; esac; '
                        'case "$c" in *threshold_check.py*) break;; esac; p=$up; done; '   # never above the tool itself
                        'for i in $(seq 200); do left=0; for q in $sig; do '      # until what was signalled is gone
                        '[ "$(awk \'{print $3}\' /proc/$q/stat 2>/dev/null || echo Z)" != Z ] && left=1; done; '
                        '[ "$left" = 0 ] && break; sleep 0.1; done; '
                        'echo "$n0"; exit 0; fi\n' + body[len("#!/bin/bash\n"):])

    def ran(self, repeat="within", tight="within"):
        self.submitted()
        self.end("r", [f + MOVED[repeat] if i == 2 else f + 0.01 for i, f in enumerate(D3)])
        self.end("td", TD)
        self.end("ta", [f + MOVED[tight] for f in TD])


@pytest.fixture
def bench(tmp_path):
    return Bench(tmp_path)


def snapshot(root):
    return TJ.snapshot(root)


def last(out):
    return out.splitlines()[-1]


# --- prepare --------------------------------------------------------------------------------------------------

def test_prepare_makes_the_three_folders_each_with_the_ph_in_of_its_run(bench):
    code, out, err = bench.run("prepare")
    assert (code, err) == (0, ""), err
    made = [line.split(": made ")[0] for line in out.splitlines()]
    assert made == list(KEYS) and all(f"made {bench.work / T.folder(key)}" in out for key in KEYS)
    texts = {key: (bench.work / T.folder(key) / "run/ph.in").read_text() for key in ("a", "d") + KEYS}
    assert texts["r"] == texts["d"]                                        # the repeat changes nothing at all
    assert texts["td"] == texts["d"].replace("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-18") != texts["d"]
    assert texts["ta"] == texts["a"].replace("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-18") != texts["a"]
    settings = {key: J.ph_settings(bench.work / T.folder(key) / "run/ph.in") for key in texts}

    def differing(first, second):
        return {name for name in set(settings[first]) | set(settings[second])
                if settings[first].get(name) != settings[second].get(name)}

    assert differing("td", "d") == {"tr2_ph"} and differing("ta", "a") == {"tr2_ph"}
    assert differing("td", "ta") == {"alpha_mix(1)", "nmix_ph"}            # the tight pair differs in the mixing alone
    assert settings["td"]["tr2_ph"] == settings["ta"]["tr2_ph"] == "1.0d-18"
    for key in KEYS:
        folder = bench.work / T.folder(key)
        mine = {name for name in snapshot(folder) if not name.startswith("logs")}
        wanted = {name for name in snapshot(bench.base)
                  if name.split("/")[0] in ("pp", "package.json", "CHAIN_MODE.txt")
                  or (name.startswith("run/") and name.count("/") == 1 and name.endswith(".in"))
                  or (name.startswith("run/tmp") and not name.startswith("run/tmp/_ph0"))}
        assert mine == wanted | {"run"}
        for name, digest in snapshot(folder).items():
            if name != "run/ph.in" and not name.startswith("logs"):
                assert snapshot(bench.base)[name] == digest, name
        assert not (bench.work / f"{T.folder(key)}.partial").exists()


def test_prepare_leaves_a_folder_that_exists_alone(bench):
    assert bench.run("prepare")[0] == 0
    before = snapshot(bench.work)
    code, out, err = bench.run("prepare")
    assert (code, err) == (0, "")
    assert out.splitlines() == [f"{key}: {bench.work / T.folder(key)} already exists, left alone" for key in KEYS]
    assert snapshot(bench.work) == before


@pytest.mark.parametrize("fault, said", [
    ("a_ph_in", "more than the mixing"),
    ("d_ph_in", "is not"),
    ("partial", "is left from an attempt that did not finish"),
    ("smoke", "does not say mode=full"),
    ("two_tr2", "times, not once"),
    ("other_tr2", "0 times, not once"),
    ("no_a2fsave", "is missing"),
    ("no_pp", "pp is missing"),
])
def test_prepare_refuses_and_creates_nothing(bench, fault, said):
    if fault in ("a_ph_in", "d_ph_in"):                       # an earlier run is not what it is recorded to be
        path = bench.work / T.folder(fault[0]) / "run/ph.in"
        path.write_text(path.read_text().replace("nq3 = 4", "nq3 = 4\n    niter_ph = 60"))
    elif fault == "partial":
        (bench.work / f"{T.folder('ta')}.partial").mkdir()
    elif fault == "smoke":
        (bench.base / "CHAIN_MODE.txt").write_text("mode=smoke\n")
    elif fault in ("two_tr2", "other_tr2"):                   # the tight line would then not replace one loose line
        new = "tr2_ph   = 1.0d-14\n ! tr2_ph   = 1.0d-14" if fault == "two_tr2" else "tr2_ph   = 1.0d-12"
        for name in ("full-nk4", "q3-a", "q3-d"):             # all three alike, so only the tr2_ph check can refuse
            path = bench.work / f"{PREFIX}-{name}" / "run/ph.in"
            path.write_text(path.read_text().replace("tr2_ph   = 1.0d-14", new))
    elif fault == "no_a2fsave":
        (bench.base / "run/tmp" / f"{PREFIX}.a2Fsave").unlink()
    elif fault == "no_pp":
        shutil.rmtree(bench.base / "pp")
    before = snapshot(bench.work)
    code, out, err = bench.run("prepare")
    assert code == 1 and out == "" and err.startswith("refusing: ") and said in err, (code, out, err)
    assert snapshot(bench.work) == before


def test_a_copy_cut_short_stops_prepare_and_leaves_the_partial_folder(bench, monkeypatch, capsys):
    copy2 = shutil.copy2

    def short(source, target, *args, **kwargs):
        done = copy2(source, target, *args, **kwargs)
        if Path(source).name == f"{PREFIX}.wfc1":
            Path(done).write_bytes(b"\x00" * 10)
        return done

    monkeypatch.setattr(T.mixing.shutil, "copy2", short)
    assert T.main(["prepare", str(bench.work)]) == 3
    err = capsys.readouterr().err
    assert err.startswith("FAILED: q3: ") and "is missing or not the size of" in err
    assert (bench.work / f"{T.folder('r')}.partial").is_dir() and not (bench.work / T.folder("r")).exists()


def test_a_ph_in_that_does_not_read_back_as_written_stops_prepare(bench, monkeypatch, capsys):
    write_text = Path.write_text

    def short(self, text, *args, **kwargs):                  # only this script writes the tight line
        return write_text(self, text[:-40] if "tr2_ph   = 1.0d-18" in text else text, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", short)
    code = T.main(["prepare", str(bench.work)])
    monkeypatch.undo()
    out, err = capsys.readouterr()
    assert code == 3 and err.startswith("FAILED: td: ") and "is not what was written" in err, (code, out, err)
    assert out.splitlines() == [out.splitlines()[0]] and out.startswith(f"r: made {bench.work / T.folder('r')} ")
    assert (bench.work / f"{T.folder('td')}.partial").is_dir()
    assert not (bench.work / T.folder("td")).exists() and not (bench.work / T.folder("ta")).exists()


# --- submit ---------------------------------------------------------------------------------------------------

def test_a_dry_run_shows_the_three_ph_jobs_and_submits_and_writes_nothing(bench):
    assert bench.run("prepare")[0] == 0
    before = {name: digest for name, digest in snapshot(bench.work).items() if "logs" not in name.split("/")}
    code, out, err = bench.run("submit", "--dry-run")
    assert (code, err) == (0, ""), err                        # the chain's two streams are shown as one, in its order
    sbatch = [line for line in out.splitlines() if line.startswith("sbatch ")]
    assert len(sbatch) == 12                                  # ph, q2r, matdyn and report for each folder
    for key, limit in (("r", "06:00:00"), ("td", "14:00:00"), ("ta", "14:00:00")):
        ph = [line for line in sbatch if "rtsc-zr6ga2ni-ph " in line and f"/{T.folder(key)}/run " in line]
        assert len(ph) == 1 and f"--time={limit}" in ph[0] and 'mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out' in ph[0]
        assert "--ntasks=16" in ph[0] and "--partition=compute" in ph[0] and "--qos=normal" in ph[0]
        assert "--constraint=cascadelake " in ph[0]            # held to the node type of the two earlier runs
        assert f"== {key}: {bench.work / T.folder(key)}, time limit {limit}" in out
    assert bench.sbatch_lines() == 8 and len(bench.log("scancel")) == 2          # nothing beyond the earlier reruns
    assert not [path for path in bench.work.glob("*.ids") if path.name.split(".")[0].endswith(KEYS)]
    assert not list(bench.work.glob("*.submitting")) and "note:" not in out
    assert all("OMP_NUM_THREADS=1 " in line and "--mem" not in line for line in sbatch)
    assert out.count("ph dry-ph\n") == 3 and out.count("report dry-report\n") == 3    # what the chain printed is shown
    after = {name: digest for name, digest in snapshot(bench.work).items() if "logs" not in name.split("/")}
    assert after == before


def test_a_dry_run_in_which_the_chain_refuses_is_a_failure(bench):
    assert bench.run("prepare")[0] == 0
    (bench.work / T.folder("td") / "JOIN.json").write_text("{}\n")      # the chain runs no ph in a joined folder
    code, out, err = bench.run("submit", "--dry-run")
    assert code == 3 and err.splitlines()[-1] == "FAILED: td: the chain's dry run ended with status 9", err
    assert f"== td: {bench.work / T.folder('td')}" in out and "== ta: " not in out
    assert bench.sbatch_lines() == 8


def test_submit_sends_each_ph_job_and_cancels_the_three_behind_it(bench):
    out, _ = bench.submitted()
    sbatch = bench.log("sbatch")[8:]
    assert len(sbatch) == 12
    assert [line.split("--time=")[1].split()[0] for line in sbatch if "rtsc-zr6ga2ni-ph " in line] == \
        ["06:00:00", "14:00:00", "14:00:00"]
    assert bench.ids("r") == {"ph": "3008", "q2r": "3009", "matdyn": "3010", "report": "3011"}
    assert {key: bench.ids(key)["ph"] for key in KEYS} == JOBS
    assert bench.log("scancel")[2:] == ["3009 3010 3011", "3013 3014 3015", "3017 3018 3019"]
    assert all(f"{key}: ph job {JOBS[key]} submitted" in out for key in KEYS)
    lines = out.splitlines()                                  # the chain's own lines are shown, each before the tool's
    assert all(lines.index(f"ph {JOBS[key]}") < lines.index(f"{key}: ph job {JOBS[key]} submitted, its job numbers "
                                                             f"kept in {bench.work / T.folder(key)}.ids") for key in KEYS)
    assert all("afterok" not in line for line in sbatch if "rtsc-zr6ga2ni-ph " in line)
    assert not list(bench.work.glob("*.submitting"))           # each is removed once its chain has ended


def test_a_second_submit_sends_nothing(bench):
    bench.submitted()
    code, out, err = bench.run("submit")
    assert code == 0, err
    assert out.count("was submitted already; left alone") == 3
    assert bench.sbatch_lines() == 20 and len(bench.log("scancel")) == 5


def test_submit_after_a_half_finished_submit_sends_only_what_is_missing(bench):
    bench.submitted()
    (bench.work / f"{T.folder('td')}.ids").unlink()
    code, out, err = bench.run("submit")
    assert code == 0, err
    assert out.count("left alone") == 2 and "td: ph job 3020 submitted" in out


def test_a_failed_scancel_is_reported_with_what_was_submitted(bench):
    assert bench.run("prepare")[0] == 0
    code, _, err = bench.run("submit", scancel_rc=1)
    marker = bench.work / f"{T.folder('r')}.submitting"
    assert code == 3 and err.splitlines()[-1].startswith("FAILED: r: scancel 3009 3010 3011"), err
    assert f"submitted: r ph job 3008. {marker} is left. Look at squeue" in err
    assert bench.ids("r")["ph"] == "3008"                    # kept, so a second submit does not send it again
    assert not (bench.work / f"{T.folder('td')}.ids").exists()
    assert marker.is_file() and bench.sbatch_lines() == 12   # the jobs behind ph are still queued
    assert marker.read_text().startswith("submit began on machine ")      # its own line, not written over
    code, out, err = bench.run("submit")                     # nothing more is sent until someone has looked
    assert code == 1 and out == "" and (f"refusing: {marker} is left: another submit is at work now, or one was cut "
                                        "off or its chain or scancel failed") in err
    assert bench.sbatch_lines() == 12
    marker.unlink()                                          # the owner has cancelled them by hand
    code, out, err = bench.run("submit")
    assert code == 0 and out.count("left alone") == 1 and "td: ph job 3012 submitted" in out, err


@pytest.mark.parametrize("signal, job, code, ids", [
    ("KILL", 3008, -9, None),                                # a dropped login, as sbatch returns the ph job
    ("INT", 3009, 130, {"ph": "3008"}),                      # Ctrl-C while the chain queues the jobs behind ph
])
def test_a_submit_that_is_cut_off_sends_no_ph_job_twice(bench, signal, job, code, ids):
    assert bench.run("prepare")[0] == 0
    ids_file, marker = bench.work / f"{T.folder('r')}.ids", bench.work / f"{T.folder('r')}.submitting"
    bench.interrupt_at(job, signal, wait_for=str(ids_file) if ids else "")
    got, out, err = bench.run("submit")
    assert got == code, (got, out, err)
    assert ("INTERRUPTED" in err) == (signal == "INT")
    sent = bench.sbatch_lines()
    assert sent == 8 + (job - 3007) and marker.is_file()     # the ph job went, and for INT the q2r job behind it
    assert (bench.ids("r") if ids_file.exists() else None) == ids
    got, out, err = bench.run("submit")
    assert got == 1 and out == "" and f"refusing: {marker} is left: another submit is at work now, or one was" in err
    quoted = re.search(r"Of the file: its first line is: submit began on machine (\S+), process (\d+), mark "
                       r"([0-9a-f]{16}); see 'If a submit is cut off' in docs/hazel-candidates\.md$", err.rstrip())
    assert quoted and quoted.group(1) == os.uname().nodename, err        # so a live submit can be told from a dead one
    assert marker.read_text().startswith(f"submit began on machine {quoted.group(1)}, process {quoted.group(2)}, mark ")
    assert bench.sbatch_lines() == sent and not (bench.work / f"{T.folder('td')}.ids").exists()
    got, out, err = bench.run("submit", "--dry-run")         # a dry run refuses too
    assert got == 1 and bench.sbatch_lines() == sent


@pytest.mark.parametrize("job, ids, said", [
    (3008, None, "the chain ended with status -9 and printed no ph job number; submitted: no ph job that this tool saw. "),
    (3009, {"ph": "3008"}, "the chain ended with status -9; submitted: r ph job 3008. "),
])
def test_a_chain_that_is_killed_leaves_the_marker_because_what_it_sent_is_not_known(bench, job, ids, said):
    assert bench.run("prepare")[0] == 0
    ids_file, marker = bench.work / f"{T.folder('r')}.ids", bench.work / f"{T.folder('r')}.submitting"
    bench.interrupt_at(job, "KILL", chain=True)              # the chain dies inside sbatch; the tool lives on
    code, out, err = bench.run("submit")
    assert code == 3 and (f"FAILED: r: {said}{marker} is left: what the chain sent is not known. Look at squeue "
                          "before doing anything else") in err, err
    sent = bench.sbatch_lines()
    assert sent == 8 + (job - 3007) and marker.is_file()     # sbatch took a job whose number the chain never printed
    assert re.fullmatch(MINE, marker.read_text())            # left as it was, not removed and made again
    assert (bench.ids("r") if ids_file.exists() else None) == ids
    assert len(bench.log("scancel")) == 2                    # the two of the earlier reruns: this submit cancelled nothing
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err
    assert bench.sbatch_lines() == sent


def test_a_chain_that_ends_well_and_names_no_ph_job_leaves_the_marker(bench):
    """sbatch --parsable prints "<job>;<cluster>" where Slurm names a cluster (its manual page). The chain then ends
    with status 0, the jobs are queued, and the tool has read no job number: what was sent is not known to it."""
    assert bench.run("prepare")[0] == 0
    stub, marker = bench.stub / "sbatch", bench.work / f"{T.folder('r')}.submitting"
    assert stub.read_text().count('echo "$n"\n') == 1
    stub.write_text(stub.read_text().replace('echo "$n"\n', 'echo "$n;hazel"\n'))
    code, out, err = bench.run("submit")
    assert code == 3 and ("FAILED: r: the chain ended with status 0 and printed no ph job number; submitted: no ph job "
                          f"that this tool saw. {marker} is left: what the chain sent is not known. Look at squeue "
                          "before doing anything else") in err, err
    assert "ph 3008;hazel\n" in out and bench.sbatch_lines() == 12 and len(bench.log("scancel")) == 2
    assert marker.is_file() and not (bench.work / f"{T.folder('r')}.ids").exists()
    assert re.fullmatch(MINE, marker.read_text())            # left as it was, not removed and made again
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err and bench.sbatch_lines() == 12


def test_a_marker_beside_any_of_the_three_folders_stops_submit_for_all(bench):
    assert bench.run("prepare")[0] == 0
    marker = bench.work / f"{T.folder('ta')}.submitting"      # the last of the three
    marker.write_text("")
    for extra in ((), ("--dry-run",)):
        code, out, err = bench.run("submit", *extra)
        assert code == 1 and out == "" and f"refusing: {marker} is left" in err, (out, err)
        assert err.rstrip().endswith("before doing anything else. Of the file: it is empty")
    assert bench.sbatch_lines() == 8 and not list(bench.work.glob(f"{PREFIX}-q3-t*.ids"))
    assert not (bench.work / f"{T.folder('r')}.ids").exists()


def test_a_chain_that_cannot_be_started_leaves_no_marker(bench, monkeypatch, capsys):
    """Nothing was sent, so nothing needs looking at: the marker goes and submit can be run again."""
    assert bench.run("prepare")[0] == 0
    real, shell = T.subprocess.Popen, {"PATH": f"{bench.stub}{os.pathsep}{os.environ['PATH']}",
                                       "HOME": str(bench.home), "STUB": str(bench.stub)}
    for name, value in shell.items():
        monkeypatch.setenv(name, value)

    def no_start(*args, **kwargs):                            # the dry runs before it start; the real chain does not
        if "DRY_RUN" in kwargs["env"]:
            return real(*args, **kwargs)
        raise OSError("the chain script cannot be run")
    monkeypatch.setattr(T.subprocess, "Popen", no_start)
    assert T.main(["submit", str(bench.work)]) == 6
    assert "the chain script cannot be run" in capsys.readouterr().err
    assert not list(bench.work.glob("*.submitting")) and not list(bench.work.glob(f"{PREFIX}-q3-[rt]*.ids"))
    monkeypatch.undo()
    code, out, err = bench.run("submit")
    assert code == 0 and all(f"{key}: ph job " in out for key in KEYS), err


def test_a_chain_that_fails_and_names_no_ph_job_leaves_the_marker(bench):
    """The tool cannot tell an sbatch that refused the job from one that took it and reported a failure (the test
    below), so the marker stays in both and someone looks at squeue first."""
    assert bench.run("prepare")[0] == 0
    marker = bench.work / f"{T.folder('r')}.submitting"
    (bench.stub / "sbatch.fail.3008").write_text("")         # sbatch refuses the repeat's ph job and queues nothing
    code, out, err = bench.run("submit")
    assert code == 3 and ("FAILED: r: the chain ended with status 1 and printed no ph job number; submitted: no ph job "
                          f"that this tool saw. {marker} is left: what the chain sent is not known") in err, err
    assert marker.is_file() and not (bench.work / f"{T.folder('r')}.ids").exists() and bench.sbatch_lines() == 8
    (bench.stub / "sbatch.fail.3008").unlink()
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err and bench.sbatch_lines() == 8
    marker.unlink()                                          # the owner has looked at squeue: nothing is queued
    code, out, err = bench.run("submit")
    assert code == 0 and all(f"{key}: ph job " in out for key in KEYS), err


@pytest.mark.parametrize("job, ids, said", [
    (3008, None, "the chain ended with status 1 and printed no ph job number; submitted: no ph job that this tool saw. "),
    (3009, {"ph": "3008"}, "the chain ended with status 1; submitted: r ph job 3008. "),
])
def test_an_sbatch_that_takes_a_job_and_reports_a_failure_sends_no_ph_job_twice(bench, job, ids, said):
    """sbatch queues the job and ends with status 1 without printing its number, so the chain stops there and names
    nothing more. A second submit must not send the ph job again, and a q2r job left queued must not go unseen."""
    assert bench.run("prepare")[0] == 0
    ids_file, marker = bench.work / f"{T.folder('r')}.ids", bench.work / f"{T.folder('r')}.submitting"
    stub = bench.stub / "sbatch"
    body = stub.read_text()
    assert body.startswith("#!/bin/bash\n")
    stub.write_text("#!/bin/bash\n"
                    'n0=$(cat "$STUB/next" 2>/dev/null || echo 3000)\n'
                    f'if [ "$n0" = {job} ] && [ ! -e "$STUB/once" ]; then touch "$STUB/once"; '
                    'echo $((n0 + 1)) > "$STUB/next"; printf "%s\\n" "$*" >> "$STUB/sbatch.log"; '
                    'echo "sbatch: error: the job was taken and the reply was lost" >&2; exit 1; fi\n'
                    + body[len("#!/bin/bash\n"):])
    code, out, err = bench.run("submit")
    assert code == 3 and (f"FAILED: r: {said}{marker} is left: what the chain sent is not known. Look at squeue "
                          "before doing anything else") in err, err
    sent = bench.sbatch_lines()
    assert sent == 8 + (job - 3007) and marker.is_file()     # the job is queued, and nothing printed its number
    assert re.fullmatch(MINE, marker.read_text())            # left as it was, not removed and made again
    assert (bench.ids("r") if ids_file.exists() else None) == ids
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err
    assert bench.sbatch_lines() == sent                      # and not one ph job more
    assert len([line for line in bench.log("sbatch")[8:] if "rtsc-zr6ga2ni-ph " in line]) == 1


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("shell, named", [
    ({"SBATCH_PARTITION": "debug"}, "SBATCH_PARTITION"),
    ({"SBATCH_MEM_PER_NODE": "1G", "SBATCH_ARRAY_INX": "0-3"}, "SBATCH_ARRAY_INX, SBATCH_MEM_PER_NODE"),
    ({"SLURM_CLUSTERS": "elsewhere"}, "SLURM_CLUSTERS"),
    ({"SLURM_HINT": "nomultithread"}, "SLURM_HINT"),
])
def test_a_shell_that_sets_what_sbatch_reads_as_options_is_refused_before_anything_is_sent(bench, shell, named, dry_run):
    """sbatch takes these as options of each job it is given (--array, --mem, --partition, ...). The chain's dry run
    does not print them, so the comparison with the job each run is to have could not see what they change."""
    assert bench.run("prepare")[0] == 0
    code, out, err = bench.run("submit", *(("--dry-run",) if dry_run else ()), shell=shell)
    assert code == 1 and out == "", (out, err)
    assert err.startswith(f"refusing: the shell sets {named}. sbatch reads these as options of every job"), err
    assert "Nothing was sent." in err and "'If submit names variables that sbatch reads'" in err
    assert not any(value in err for value in shell.values())              # their names, not their values
    assert bench.sbatch_lines() == 8 and len(bench.log("scancel")) == 2
    assert not list(bench.work.glob("*.submitting")) and not list(bench.work.glob(f"{PREFIX}-q3-[rt]*.ids"))


@pytest.mark.parametrize("dry_run", [True, False])
def test_slurm_variables_that_are_no_options_of_a_job_are_named_and_passed_on(bench, dry_run):
    """SLURM_CONF names the configuration file sbatch reads. A site may set it in every login shell, so it is not
    refused; the tool cannot compare what it changes, so it is shown before anything is sent."""
    assert bench.run("prepare")[0] == 0
    shell = {"SLURM_CONF": "/etc/slurm/elsewhere.conf", "SLURM_UMASK": "022", "SLURM_JOB_ID": "77", "BASH_ENV": "/nowhere"}
    code, out, err = bench.run("submit", *(("--dry-run",) if dry_run else ()), shell=shell)
    assert code == 0 and out.count("== ") == 3, (out, err)
    assert out.splitlines()[:2] == [
        "note: the shell sets BASH_ENV, which bash would take in when it starts the chain script; not passed on to the "
        "chain or to its jobs",
        "note: the shell sets SLURM_CONF, SLURM_JOB_ID, SLURM_UMASK; passed on to the chain and to its jobs. sbatch may "
        "read some of these (SLURM_CONF names its configuration file), and the chain's dry run does not show what they "
        "change"]
    assert out.count("note: ") == 2 and "elsewhere" not in out           # their names, not their values


def test_a_shell_that_sets_none_of_them_gets_no_note(bench):
    assert bench.run("prepare")[0] == 0
    code, out, err = bench.run("submit", "--dry-run")
    assert code == 0 and "note:" not in out + err and out.startswith("== r: "), (out, err)


def test_the_paragraphs_the_messages_point_to_are_in_the_record():
    source, plan = SCRIPT.read_text(encoding="utf-8"), (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    cited = set(re.findall(r"'(If [^']+)'", "".join(re.findall(r'"([^"\n]*)"', source))))   # a message spans literals
    assert cited == {"If a submit is cut off", "If submit names variables that sbatch reads"}
    section = plan.split("## Stopping-test runs of q-point 3, 2026-12-15")[1].split("\n## ")[0]
    for name in cited:
        assert section.count(f"\n**{name}.** ") == 1, name


STARTUP = [("BASHOPTS", "nullglob"), ("BASH_COMPAT", "4.2"), ("BASH_ENV", "/nowhere/site-init.sh"),
           ("CDPATH", "/nowhere"), ("FUNCNEST", "1"), ("POSIXLY_CORRECT", "y"), ("POSIX_PEDANTIC", "y"),
           ("SHELLOPTS", "noclobber"), ("TMOUT", "1"), ("BASH_FUNC_ml%%", "() {  echo ml\n}")]


def test_the_list_of_what_is_withheld_is_the_one_tried_here():
    assert sorted(T.SHELL_STARTUP) == sorted(name for name, _ in STARTUP[:-1]) == list(T.SHELL_STARTUP)
    assert T.SBATCH_ALSO == ("SLURM_CLUSTERS", "SLURM_HINT")
    assert not set(T.SHELL_STARTUP) & set(T.CHAIN_SETTINGS)


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("name, value", STARTUP)
def test_what_bash_takes_in_when_it_starts_reaches_neither_the_chain_nor_sbatch_nor_scancel(bench, name, value, dry_run,
                                                                                            monkeypatch, capfd):
    """Each of these changes what a bash script does (tried on bash 5.2.21), so none is passed on: the chain script,
    and the stand-ins for sbatch and scancel under it, each record the environment they were given."""
    assert bench.run("prepare")[0] == 0
    wrapper = bench.stub / "chain-seen.sh"
    wrapper.write_text(f'#!/bin/bash\nenv -0 > "$STUB/seen.chain.$$"\nexec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    for stub in ("sbatch", "scancel"):
        body = (bench.stub / stub).read_text()
        assert body.startswith("#!/bin/bash\n")
        (bench.stub / stub).write_text(f'#!/bin/bash\nenv -0 > "$STUB/seen.{stub}.$$"\n' + body[len("#!/bin/bash\n"):])
    (bench.stub / "scancel.rc").write_text("0\n")
    for key, text in (("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}"), ("HOME", str(bench.home)),
                      ("STUB", str(bench.stub)), (name, value)):
        monkeypatch.setenv(key, text)
    code = T.main(["submit", "--dry-run", str(bench.work)] if dry_run else ["submit", str(bench.work)])
    out, err = capfd.readouterr()
    assert code == 0, err
    assert out.splitlines()[0] == (f"note: the shell sets {name}, which bash would take in when it starts the chain "
                                   "script; not passed on to the chain or to its jobs")
    assert "/nowhere" not in out and "echo ml" not in out      # its name, not its value
    seen = {kind: [{entry.split("=", 1)[0] for entry in path.read_text().split("\0") if entry}
                   for path in bench.stub.glob(f"seen.{kind}.*")] for kind in ("chain", "sbatch", "scancel")}
    assert [len(seen[kind]) for kind in ("chain", "sbatch", "scancel")] == ([3, 0, 0] if dry_run else [6, 12, 3])
    for kind, environments in seen.items():
        for names in environments:
            assert name not in names and {"PATH", "HOME", "STUB"} <= names, (kind, sorted(names))


def test_a_function_exported_under_the_name_of_a_command_does_not_make_the_dry_run_send(bench):
    """Passed on to the chain's shell, this function called sbatch once in the dry run of each folder."""
    assert bench.run("prepare")[0] == 0
    rogue = '() {  sbatch --job-name=rogue --wrap=true > /dev/null; command dirname "$@"\n}'
    code, out, err = bench.run("submit", "--dry-run", shell={"BASH_FUNC_dirname%%": rogue})
    assert code == 0 and out.splitlines()[0].startswith("note: the shell sets BASH_FUNC_dirname%%, which bash "), err
    assert bench.sbatch_lines() == 8 and not any("rogue" in line for line in bench.log("sbatch"))


@pytest.mark.parametrize("dry_run", [True, False])
def test_a_file_that_bash_would_run_before_the_chain_is_not_passed_on(bench, dry_run):
    """bash runs the file BASH_ENV names before a script, so it could set again what the tool withheld from the
    environment (with it passed on, this file gave -nk 2 and a time limit of ten seconds)."""
    assert bench.run("prepare")[0] == 0
    sets = bench.stub / "site-init.sh"
    sets.write_text('NK=2\nPH_TIME=00:00:10\nDRY_RUN=0\necho "$0" >> "$STUB/site-init.ran"\n')
    shell = {"BASH_ENV": str(sets), "SHELLOPTS": "noclobber", "BASH_FUNC_ml%%": "() {  echo ml\n}"}
    code, out, err = bench.run("submit", *(("--dry-run",) if dry_run else ()), shell=shell)
    assert code == 0, err
    assert out.splitlines()[0] == ("note: the shell sets BASH_ENV, BASH_FUNC_ml%%, SHELLOPTS, which bash would take in "
                                   "when it starts the chain script; not passed on to the chain or to its jobs")
    assert out.count("note: ") == 1 and str(sets) not in out  # their names, not their values
    assert not (bench.stub / "site-init.ran").exists()       # neither the chain nor a stand-in under it ran the file
    lines = [line for line in out.splitlines() if line.startswith("sbatch ")] if dry_run else bench.log("sbatch")[8:]
    ph = [line for line in lines if "rtsc-zr6ga2ni-ph " in line]
    assert len(ph) == 3 and all("ph.x -nk 4 " in line and "--time=00:00:10" not in line for line in ph)
    assert bench.sbatch_lines() == (8 if dry_run else 20)


RACES = [("r", "submitting", "so another submit is at work on zr6ga2ni-q3-r or was cut off there", "nothing"),
         ("r", "ids", "so another submit has sent this run", "nothing"),
         ("td", "submitting", "so another submit is at work on zr6ga2ni-q3-td or was cut off there", "r ph job 3008"),
         ("td", "ids", "so another submit has sent this run", "r ph job 3008")]


@pytest.mark.parametrize("key, kind, said, sent", RACES)
def test_a_submit_stops_at_a_folder_that_another_submit_took_while_it_prepared(bench, key, kind, said, sent, monkeypatch,
                                                                              capfd):
    """Two submits started together both find no .submitting and no .ids file at first. Here the other one's file
    appears while this one's dry runs go: its .submitting file (it is at work on the folder) or its .ids file (it
    has sent the run and gone on). This one must not write over the file, and must send nothing for that folder."""
    assert bench.run("prepare")[0] == 0
    other = bench.work / f"{T.folder(key)}.{kind}"
    wrapper = bench.stub / "chain-raced.sh"
    wrapper.write_text(f'#!/bin/bash\nif [ -n "${{DRY_RUN:-}}" ]; then echo "the other one" > "{other}"; fi\n'
                       f'exec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    (bench.stub / "scancel.rc").write_text("0\n")
    for name, value in (("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}"), ("HOME", str(bench.home)),
                        ("STUB", str(bench.stub))):
        monkeypatch.setenv(name, value)
    code = T.main(["submit", str(bench.work)])
    out, err = capfd.readouterr()
    assert code == 3 and err.splitlines()[-1].startswith(f"FAILED: {key}: {other} has appeared since this submit looked "
                                                          f"for it, {said}. "), (out, err)
    assert f"This one sent nothing for it; submitted by this one: {sent}. Look at squeue" in err
    assert other.read_text() == "the other one\n"            # not written over
    before = 4 if key == "td" else 0                         # the repeat's four jobs went first, as they should
    assert bench.sbatch_lines() == 8 + before and len(bench.log("scancel")) == 2 + (before > 0)
    markers = sorted(path.name for path in bench.work.glob("*.submitting"))
    assert markers == ([other.name] if kind == "submitting" else [])      # this one leaves no marker of its own
    assert not (bench.work / f"{T.folder('ta')}.ids").exists()


def test_a_marker_removed_by_hand_while_the_chain_runs_does_not_stop_the_submit(bench, monkeypatch, capfd):
    """The chain ended well and named its job, so nothing is unknown; that the file is gone already is no fault."""
    assert bench.run("prepare")[0] == 0
    wrapper = bench.stub / "chain-tidied.sh"
    wrapper.write_text(f'#!/bin/bash\nif [ -z "${{DRY_RUN:-}}" ]; then rm "{bench.work}"/*.submitting; fi\n'
                       f'exec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    (bench.stub / "scancel.rc").write_text("0\n")
    for name, value in (("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}"), ("HOME", str(bench.home)),
                        ("STUB", str(bench.stub))):
        monkeypatch.setenv(name, value)
    code = T.main(["submit", str(bench.work)])
    out, err = capfd.readouterr()
    assert code == 0 and "rm: " not in err, (out, err)          # each marker was there for the wrapper to remove
    assert bench.sbatch_lines() == 20 and sorted(bench.ids(key)["ph"] for key in KEYS) == ["3008", "3012", "3016"]
    for key in KEYS:
        assert (f"{key}: note: {bench.work / T.folder(key)}.submitting was removed while this submit ran; the run is "
                f"recorded in {bench.work / T.folder(key)}.ids\n{key}: ph job {JOBS[key]} submitted") in out
    assert not list(bench.work.glob("*.submitting"))


MINE = (r"submit began on machine \S+, process \d+, mark ([0-9a-f]{16}); see 'If a submit is cut off' in "
        r"docs/hazel-candidates\.md\n")              # the one line a submit writes into the file it creates
LEFT = (r"left by the submit of machine \S+, process \d+, mark [0-9a-f]{16}, which failed after its own file had been "
        r"removed or changed\n")


def wrapped(bench, monkeypatch, name, before_the_real_run):
    """Run submit in this process with a chain script that first does something in the real run of each folder."""
    wrapper = bench.stub / name
    wrapper.write_text(f'#!/bin/bash\nif [ -z "${{DRY_RUN:-}}" ]; then {before_the_real_run}; fi\n'
                       f'exec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    for key, value in (("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}"), ("HOME", str(bench.home)),
                       ("STUB", str(bench.stub))):
        monkeypatch.setenv(key, value)
    return T.main(["submit", str(bench.work)])


@pytest.mark.parametrize("put, quoted", [
    ('echo "submit began on machine elsewhere" > "{marker}"', "its first line is: submit began on machine elsewhere"),
    ('rm "{marker}"; mkdir "{marker}"', "it cannot be read"),            # not a file that can be read as this one's
])
def test_a_marker_that_another_submit_has_replaced_is_left_and_the_submit_fails(bench, monkeypatch, capfd, put, quoted):
    """Someone removes the .submitting file while its submit is at work, and a second submit creates its own. The
    first must not remove the second's file, and must say that the run may have been sent twice."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("0\n")
    marker, ids = bench.work / f"{T.folder('r')}.submitting", bench.work / f"{T.folder('r')}.ids"
    code = wrapped(bench, monkeypatch, "chain-taken.sh", put.format(marker=marker))
    out, err = capfd.readouterr()
    assert code == 3 and err.splitlines()[-1] == (
        f"FAILED: r: {marker} no longer holds the line this submit wrote into it and no more ({quoted}): another "
        "submit has written there, and may have sent this run as well or left a job of it that no file names. This "
        f"one's ph job 3008 is the one in {ids}; submitted: r ph job 3008. {marker} is left. Look at squeue before "
        "doing anything else"), (out, err)
    assert marker.is_dir() or marker.read_text() == "submit began on machine elsewhere\n"   # the other's, as it was
    assert bench.ids("r")["ph"] == "3008" and bench.log("scancel")[2:] == ["3009 3010 3011"]
    assert bench.sbatch_lines() == 12 and not (bench.work / f"{T.folder('td')}.ids").exists()


@pytest.mark.parametrize("scancel_rc", [0, 1])
def test_a_run_that_another_submit_has_recorded_meanwhile_is_not_written_over(bench, monkeypatch, capfd, scancel_rc):
    """With its .submitting file removed, a second submit can send the same run. Whichever comes second to the .ids
    file must not write over it: its own ph job's number goes into the .submitting file and into the message."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text(f"{scancel_rc}\n")
    marker, ids = bench.work / f"{T.folder('r')}.submitting", bench.work / f"{T.folder('r')}.ids"
    code = wrapped(bench, monkeypatch, "chain-raced.sh", f'echo "ph 4000" > "{ids}"')
    out, err = capfd.readouterr()
    assert code == 3 and ids.read_text() == "ph 4000\n", (out, err)       # the other's record, as it was
    said = re.fullmatch(r"the submit of machine \S+, process \d+, mark [0-9a-f]{16} sent ph job 3008 for this run, "
                        rf"which is in no \.ids file: another submit had written {re.escape(ids.name)} first\n",
                        marker.read_text())
    assert said, marker.read_text()
    if scancel_rc:
        assert err.splitlines()[-1].startswith("FAILED: r: scancel 3009 3010 3011 ended with status 1; submitted: r ph "
                                               f"job 3008. {marker} is left. Look at squeue"), err
    else:
        assert err.splitlines()[-1] == (
            f"FAILED: r: {ids} was written by another submit while this one sent the same run, so the run has been "
            "sent twice. This one's ph job 3008 is in no .ids file: cancel it with scancel 3008. Submitted: r ph job "
            f"3008. {marker} is left and names that job. Look at squeue before doing anything else"), err
    assert bench.log("scancel")[2:] == ["3009 3010 3011"] and bench.sbatch_lines() == 12
    assert "ph 3008\n" in out and not (bench.work / f"{T.folder('td')}.ids").exists()


@pytest.mark.parametrize("fault, said", [
    ("sbatch", "the chain ended with status 1 and printed no ph job number"),
    ("scancel", "scancel 3009 3010 3011 ended with status 1"),
])
def test_a_marker_removed_by_hand_is_there_again_after_a_failure(bench, monkeypatch, capfd, fault, said):
    """"<marker> is left" must be true of what is on disk, or the next submit would not be stopped."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("1\n" if fault == "scancel" else "0\n")
    if fault == "sbatch":
        (bench.stub / "sbatch.fail.3008").write_text("")
    marker = bench.work / f"{T.folder('r')}.submitting"
    code = wrapped(bench, monkeypatch, "chain-tidied.sh", f'rm "{marker}"')
    out, err = capfd.readouterr()
    assert code == 3 and f"FAILED: r: {said}" in err and f"{marker} is left" in err and "rm: " not in err, (out, err)
    assert re.fullmatch(LEFT, marker.read_text()), marker.read_text()
    monkeypatch.undo()
    (bench.stub / "scancel.rc").write_text("0\n")
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err and "Of the file: its first line is: left by the" in err


def test_a_marker_removed_while_its_submit_is_at_work_loses_no_job_number(bench):
    """What a review did: the first submit is inside sbatch when its .submitting file is removed by hand and a
    second submit is started. Both send the repeat's ph job. Before, the second's .ids was written over the first's
    or the first's over the second's, one number was lost, and no .submitting file was left."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("0\n")
    stub, gate = bench.stub / "sbatch", bench.stub / "go"
    body = stub.read_text()
    assert body.startswith("#!/bin/bash\n")
    stub.write_text('#!/bin/bash\nif mkdir "$STUB/held" 2>/dev/null; then '             # the first call of all waits
                    'for i in $(seq 600); do [ -e "$STUB/go" ] && break; sleep 0.1; done; fi\n'
                    + body[len("#!/bin/bash\n"):])
    env = {"PATH": f"{bench.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(bench.home), "STUB": str(bench.stub)}

    def start():
        return subprocess.Popen([sys.executable, str(SCRIPT), "submit", str(bench.work)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=env, preexec_fn=as_at_a_terminal)
    marker, ids = bench.work / f"{T.folder('r')}.submitting", bench.work / f"{T.folder('r')}.ids"
    first = start()
    try:
        for _ in range(600):                                  # until the first is inside sbatch, its marker in place
            if marker.exists() and (bench.stub / "held").exists():
                break
            time.sleep(0.1)
        else:
            pytest.fail("the first submit did not reach sbatch")
        assert f"on machine {os.uname().nodename}, process {first.pid}, mark " in marker.read_text()
        marker.unlink()                                       # by hand, while the submit that created it is at work
        out2, err2 = start().communicate(timeout=120)         # the second goes through: nothing tells it of the first
        assert "r: ph job 3008 submitted" in out2 and all(f"{key}: ph job " in out2 for key in KEYS), (out2, err2)
        assert not marker.exists() and bench.ids("r")["ph"] == "3008"
    finally:
        gate.write_text("")                                   # the first one's sbatch goes on
    out1, err1 = first.communicate(timeout=120)
    mine = re.search(r"^ph (\d+)$", out1, re.M).group(1)
    assert first.returncode == 3 and mine != "3008", (out1, err1)
    assert f"This one's ph job {mine} is in no .ids file: cancel it with scancel {mine}." in err1
    assert bench.ids("r")["ph"] == "3008"                     # the second's record, not written over
    assert f"sent ph job {mine} for this run" in marker.read_text()       # and the first's number is on disk
    code, out, err = bench.run("submit")
    assert code == 1 and f"refusing: {marker} is left" in err and f"sent ph job {mine} for this run" in err


@pytest.mark.parametrize("fault, said", [
    ("sbatch", "the chain ended with status 1 and printed no ph job number"),
    ("scancel", "scancel 3009 3010 3011 ended with status 1"),
])
def test_a_failure_adds_its_line_to_a_file_that_is_not_this_submits_own(bench, monkeypatch, capfd, fault, said):
    """With its own .submitting file removed and another submit's in its place, a submit that fails must not leave
    that file as the other's own: the other would remove it when it ends well, and nothing would stop the next."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("1\n" if fault == "scancel" else "0\n")
    if fault == "sbatch":
        (bench.stub / "sbatch.fail.3008").write_text("")
    marker = bench.work / f"{T.folder('r')}.submitting"
    code = wrapped(bench, monkeypatch, "chain-taken-fails.sh", f'echo "submit began on machine elsewhere" > "{marker}"')
    out, err = capfd.readouterr()
    assert code == 3 and f"FAILED: r: {said}" in err and f"{marker} is left" in err, (out, err)
    assert re.fullmatch("submit began on machine elsewhere\n" + LEFT, marker.read_text()), marker.read_text()
    monkeypatch.undo()
    (bench.stub / "scancel.rc").write_text("0\n")
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and err.rstrip().endswith(
        "Of the file: its first line is: submit began on machine elsewhere (and 1 more: read the file)"), (out, err)


def test_a_failure_beside_a_folder_of_that_name_is_still_a_failure_with_its_message(bench, monkeypatch, capfd):
    """A line cannot be added to a folder, but a folder of that name stops the next submit as a file does."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "sbatch.fail.3008").write_text("")
    marker = bench.work / f"{T.folder('r')}.submitting"
    code = wrapped(bench, monkeypatch, "chain-folder.sh", f'rm "{marker}"; mkdir "{marker}"')
    out, err = capfd.readouterr()
    assert code == 3 and "FAILED: r: the chain ended with status 1 and printed no ph job number" in err, (out, err)
    assert f"{marker} is left" in err and "Traceback" not in err and marker.is_dir()
    monkeypatch.undo()
    code, out, err = bench.run("submit")
    assert code == 1 and err.rstrip().endswith("Of the file: it cannot be read"), (out, err)


def test_a_submit_that_fails_beside_another_submits_file_keeps_that_file_from_being_removed(bench):
    """What a review of the fifth version did: the first submit is inside sbatch when its .submitting file is removed
    by hand, and a second submit creates its own and is inside sbatch too. The first one's sbatch then takes a job
    and reports a failure, so that job's number is never printed. Before, the first left the second's file as it
    was, the second ended well and removed it, and a ph job that no file named was queued with no file left."""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("0\n")
    stub = bench.stub / "sbatch"
    body = stub.read_text()
    assert body.startswith("#!/bin/bash\n") and (bench.stub / "next").read_text().strip() == "3008"
    wait = 'for i in $(seq 600); do [ -e "$STUB/go{n}" ] && break; sleep 0.1; done'
    stub.write_text('#!/bin/bash\n'
                    'if mkdir "$STUB/held1" 2>/dev/null; then ' + wait.format(n=1) + '\n'    # the first call of all:
                    '  n=$(cat "$STUB/next"); echo $((n + 1)) > "$STUB/next"; '               # it takes a job and
                    'printf "%s\\n" "$*" >> "$STUB/sbatch.log"; exit 1\n'                    # reports a failure
                    'elif mkdir "$STUB/held2" 2>/dev/null; then ' + wait.format(n=2) + '; fi\n'   # the second waits too
                    + body[len("#!/bin/bash\n"):])
    env = {"PATH": f"{bench.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(bench.home), "STUB": str(bench.stub)}

    def start():
        return subprocess.Popen([sys.executable, str(SCRIPT), "submit", str(bench.work)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=env, preexec_fn=as_at_a_terminal)

    marker = bench.work / f"{T.folder('r')}.submitting"

    def inside_sbatch(process, held):
        """Wait until this submit's own .submitting file is in place and its sbatch is being held."""
        for _ in range(600):
            if (bench.stub / held).exists() and marker.exists() and f"process {process.pid}, mark " in marker.read_text():
                return
            time.sleep(0.1)
        pytest.fail(f"the submit {process.pid} did not reach sbatch")

    first, second, ends = start(), None, {}
    try:
        inside_sbatch(first, "held1")
        marker.unlink()                                       # by hand, while the submit that created it is at work
        second = start()
        inside_sbatch(second, "held2")                        # the second's own file is there now
        theirs = marker.read_text()
        (bench.stub / "go1").write_text("")                   # the first one's sbatch takes job 3008 and fails
        ends[1] = first.communicate(timeout=120)
        added = marker.read_text()
    finally:
        for gate in ("go1", "go2"):
            (bench.stub / gate).write_text("")
        for n, process in ((1, first), (2, second)):
            if process is not None and n not in ends:
                ends[n] = process.communicate(timeout=120)
    (out1, err1), (out2, err2) = ends[1], ends[2]
    assert first.returncode == 3 and "printed no ph job number" in err1 and f"{marker} is left" in err1, (out1, err1)
    assert added.startswith(theirs) and re.fullmatch(LEFT, added[len(theirs):]), added     # a line was added to it
    assert f"process {first.pid}, mark " in added[len(theirs):]
    assert second.returncode == 3 and "ph 3009\n" in out2, (out2, err2)                    # the run was sent twice
    assert "no longer holds the line this submit wrote into it and no more" in err2, err2
    assert "(and 1 more: read the file)" in err2 and "This one's ph job 3009 is the one in" in err2, err2
    assert marker.read_text() == added and bench.ids("r")["ph"] == "3009"                  # nothing removed
    assert bench.sbatch_lines() == 13 and bench.log("scancel")[2:] == ["3010 3011 3012"]
    code, out, err = bench.run("submit")
    assert code == 1 and f"refusing: {marker} is left" in err and bench.sbatch_lines() == 13, (out, err)


def test_the_refusal_quotes_one_line_of_the_file_cut_short_and_nothing_that_does_not_print(bench):
    assert bench.run("prepare")[0] == 0
    marker = bench.work / f"{T.folder('td')}.submitting"
    marker.write_text("first\x1b[31m line " + "x" * 300 + "\nsecond line\n")
    code, out, err = bench.run("submit")
    assert code == 1 and out == "" and bench.sbatch_lines() == 8, (out, err)
    assert err.rstrip().endswith("Of the file: its first line is: first?[31m line " + "x" * (200 - len("first.[31m line "))
                                 + " (and 1 more: read the file)")
    assert "second line" not in err and "\x1b" not in err


def test_each_submit_writes_a_mark_of_its_own_into_the_file(bench):
    """The line names the machine and the process, and a process number can come round again; the mark tells two
    submits apart even then."""
    assert bench.run("prepare")[0] == 0
    marker, marks = bench.work / f"{T.folder('r')}.submitting", []
    (bench.stub / "sbatch.fail.3008").write_text("")         # each submit fails at the repeat and leaves its file
    for _ in range(2):
        assert bench.run("submit")[0] == 3
        marks.append(re.fullmatch(MINE, marker.read_text()).group(1))
        marker.unlink()
    assert marks[0] != marks[1]


def test_two_submits_started_at_the_same_moment_send_each_ph_job_once(bench):
    """Whichever of the two creates a folder's .submitting file first goes on; the other stops. (With the file
    written and not created, both went on and the repeat's ph job was sent twice.)"""
    assert bench.run("prepare")[0] == 0
    (bench.stub / "scancel.rc").write_text("0\n")
    env = {"PATH": f"{bench.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(bench.home), "STUB": str(bench.stub)}
    both = [subprocess.Popen([sys.executable, str(SCRIPT), "submit", str(bench.work)], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env, preexec_fn=as_at_a_terminal) for _ in range(2)]
    ends = [process.communicate() + (process.returncode,) for process in both]
    ph = [line for line in bench.log("sbatch")[8:] if "rtsc-zr6ga2ni-ph " in line]
    assert len(ph) == 3 and bench.sbatch_lines() == 20, ends
    assert sorted(code for _, _, code in ends)[0] == 0, ends  # one of them finished; the other stopped or found all done
    assert not list(bench.work.glob("*.submitting")) and sorted(bench.ids(key)["ph"] for key in KEYS) == \
        ["3008", "3012", "3016"]


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("line, said", [
    ("NK=2", "--wrap is 'mpirun -np 16 ph.x -nk 2 -in ph.in > ph.out', not 'mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out'"),
    ("PH_TIME=00:00:10", "--time is '00:00:10', not '06:00:00'"),
    ("MEM=1G", "--mem is given"),
    ("CONSTRAINT=broadwell", "--constraint is 'broadwell', not 'cascadelake'"),
    ("CONSTRAINT=", "--constraint is not given"),
    ("OMP_THREADS=4", "--export is 'ALL,OMP_NUM_THREADS=4', not 'ALL,OMP_NUM_THREADS=1'"),
    ("LAUNCHER=srun", "--wrap is 'srun ph.x -nk 4 -in ph.in > ph.out', not"),
    ("START_AT=scf", "it would send the jobs rtsc-zr6ga2ni-scf, rtsc-zr6ga2ni-ph, rtsc-zr6ga2ni-q2r, "
                     "rtsc-zr6ga2ni-matdyn, rtsc-zr6ga2ni-report, not rtsc-zr6ga2ni-ph, "),
    ("LOCAL=1", "it would send the jobs none, not rtsc-zr6ga2ni-ph, "),
])
def test_a_chain_that_would_send_another_job_is_refused_before_anything_is_sent(bench, line, said, dry_run, monkeypatch,
                                                                               capfd):
    """Whatever changes what the chain does (here a chain script that sets one of its own settings), its own dry run
    shows what it would send, and the tool refuses before anything goes."""
    assert bench.run("prepare")[0] == 0
    wrapper = bench.stub / "chain-changed.sh"
    wrapper.write_text(f'#!/bin/bash\nexport {line}\nexec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    (bench.stub / "scancel.rc").write_text("0\n")
    for name, value in (("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}"), ("HOME", str(bench.home)),
                        ("STUB", str(bench.stub))):
        monkeypatch.setenv(name, value)
    code = T.main(["submit", "--dry-run", str(bench.work)] if dry_run else ["submit", str(bench.work)])
    out, err = capfd.readouterr()
    assert code == 1 and "refusing: r: the chain would not send the ph job this run is to have: " in err, (out, err)
    assert said in err and "Nothing was sent." in err
    assert bench.sbatch_lines() == 8 and len(bench.log("scancel")) == 2
    assert not list(bench.work.glob("*.submitting")) and not list(bench.work.glob(f"{PREFIX}-q3-[rt]*.ids"))
    assert ("== r: " in out) == dry_run and "== td: " not in out          # a dry run shows the lines it refuses


def test_what_the_chain_would_send_is_compared_option_by_option():
    target = Path("/work/rtsc") / T.folder("td")
    good = ("resuming at ph; inputs are left\nsbatch --parsable --job-name=rtsc-zr6ga2ni-ph --partition=compute "
            f"--qos=normal --nodes=1 --ntasks=16 --time=14:00:00 --chdir={target}/run "
            f"--export=ALL,OMP_NUM_THREADS=1 --output={target}/logs/%x.%j.out --error={target}/logs/%x.%j.err "
            '--constraint=cascadelake --wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"\nph dry-ph\n'
            + "".join(f"sbatch --parsable --job-name=rtsc-zr6ga2ni-{step} --dependency=afterok:dry\n"
                      for step in ("q2r", "matdyn", "report")))
    assert T.plan_faults("td", target, good) == []
    assert T.plan_faults("r", target, good) == ["--time is '14:00:00', not '06:00:00'"]
    for old, new, fault in (
            ("--partition=compute", "--partition=debug", "--partition is 'debug', not 'compute'"),
            ("--qos=normal", "--qos=long", "--qos is 'long', not 'normal'"),
            ("--nodes=1", "--nodes=2", "--nodes is '2', not '1'"),
            ("--ntasks=16", "--ntasks=8", "--ntasks is '8', not '16'"),
            (f"--chdir={target}/run", "--chdir=/elsewhere/run", f"--chdir is '/elsewhere/run', not '{target}/run'"),
            (f"--output={target}/logs", "--output=/elsewhere", f"--output is '/elsewhere/%x.%j.out', not '{target}/logs/%x.%j.out'"),
            (f"--error={target}/logs", "--error=/elsewhere", f"--error is '/elsewhere/%x.%j.err', not '{target}/logs/%x.%j.err'"),
            ("--parsable --job-name=rtsc-zr6ga2ni-ph", "--job-name=rtsc-zr6ga2ni-ph", "--parsable is not given"),
            ("--parsable --job-name=rtsc-zr6ga2ni-ph", "--parsable=x --job-name=rtsc-zr6ga2ni-ph",
             "--parsable is 'x', not ''"),
            ("--nodes=1", "--nodes=1 --dependency=afterok:7", "--dependency is given"),
            ("--constraint=cascadelake", "--constraint=haswell", "--constraint is 'haswell', not 'cascadelake'"),
            ("--constraint=cascadelake ", "", "--constraint is not given"),
            ("--constraint=cascadelake", "--constraint=cascadelake|broadwell",
             "--constraint is 'cascadelake|broadwell', not 'cascadelake'"),
            ("--nodes=1", "--nodes=1 --time=14:00:00", "an option is given twice"),
            ('ph.out"', "ph.out", "its sbatch lines cannot be read")):
        assert good.count(old) >= 1
        assert T.plan_faults("td", target, good.replace(old, new, 1)) == [fault], (old, new)
    assert T.plan_faults("td", target, good.replace("sbatch --parsable --job-name=rtsc-zr6ga2ni-report", "report")) == \
        ["it would send the jobs rtsc-zr6ga2ni-ph, rtsc-zr6ga2ni-q2r, rtsc-zr6ga2ni-matdyn, not rtsc-zr6ga2ni-ph, "
         "rtsc-zr6ga2ni-q2r, rtsc-zr6ga2ni-matdyn, rtsc-zr6ga2ni-report"]


def test_a_real_submit_whose_dry_run_fails_sends_nothing_and_leaves_no_marker(bench):
    assert bench.run("prepare")[0] == 0
    (bench.work / T.folder("ta") / "JOIN.json").write_text("{}\n")      # the chain runs no ph in a joined folder
    code, out, err = bench.run("submit")
    assert code == 3 and err.splitlines()[-1] == "FAILED: ta: the chain's dry run ended with status 9; nothing was sent"
    assert "was joined from other runs" in out                # why, in the chain's own words
    assert bench.sbatch_lines() == 8 and not list(bench.work.glob("*.submitting"))
    assert not list(bench.work.glob(f"{PREFIX}-q3-[rt]*.ids"))               # not even the two that were ready


def test_every_setting_the_chain_reads_from_its_environment_is_one_the_script_withholds():
    """If the chain gains a setting, this fails until the script withholds it or the test says why it need not."""
    chain = (ROOT / "scripts/hpc/submit_phonon_chain.sh").read_text(encoding="utf-8")
    used = set(re.findall(r"\$\{?#?([A-Z][A-Z0-9_]*)", chain))
    its_own = {"CHAIN_NAME", "PREFIX", "RUN_DIR", "COPY_ITEMS",          # set by the package's chain.conf
               "FULL_PH_TIME", "SECONDS", "PPID",                        # set by the chain or by bash
               "HOME"}                                                   # read to refuse a run folder under it
    assert used - its_own == set(T.CHAIN_SETTINGS), sorted(used - its_own ^ set(T.CHAIN_SETTINGS))
    assert list(T.CHAIN_SETTINGS) == sorted(T.CHAIN_SETTINGS) and (T.TASKS, T.POOLS) == ("16", "4")


def test_a_chain_that_stops_after_ph_keeps_the_ph_job_so_it_is_not_sent_twice(bench):
    assert bench.run("prepare")[0] == 0
    marker = bench.work / f"{T.folder('r')}.submitting"
    (bench.stub / "sbatch.fail.3009").write_text("")         # sbatch refuses the repeat's q2r job
    code, out, err = bench.run("submit")
    assert code == 3 and err.splitlines()[-1].startswith("FAILED: r: the chain ended with status 1; "
                                                          f"submitted: r ph job 3008. {marker} is left"), err
    assert bench.ids("r") == {"ph": "3008"} and marker.is_file()
    (bench.stub / "sbatch.fail.3009").unlink()
    code, out, err = bench.run("submit")                     # nothing more goes until someone has looked
    assert code == 1 and out == "" and f"refusing: {marker} is left" in err and bench.sbatch_lines() == 9
    marker.unlink()
    code, out, err = bench.run("submit")                     # only the two tight runs go now
    assert code == 0 and out.count("left alone") == 1 and "td: ph job 3009 submitted" in out, err
    assert len([line for line in bench.log("sbatch")[8:] if "rtsc-zr6ga2ni-ph " in line]) == 3


@pytest.mark.parametrize("dry_run", [False, True])
def test_the_chain_is_given_the_settings_of_the_earlier_reruns_whatever_the_shell_holds(bench, dry_run, monkeypatch,
                                                                                         capfd):
    assert bench.run("prepare")[0] == 0
    wrapper = bench.stub / "chain-seen.sh"                    # records what the chain is given, then runs the chain
    wrapper.write_text(f'#!/bin/bash\nenv > "$STUB/chain.env.$$"\nexec "{T.mixing.CHAIN}" "$@"\n')
    wrapper.chmod(0o755)
    monkeypatch.setattr(T.mixing, "CHAIN", wrapper)
    (bench.stub / "scancel.rc").write_text("0\n")
    shell = {"PATH": f"{bench.stub}{os.pathsep}{os.environ['PATH']}", "HOME": str(bench.home), "STUB": str(bench.stub),
             "DRY_RUN": "1", "LOCAL": "1", "PH_TIME": "00:01:00", "CHAIN_MODE": "smoke", "START_AT": "scf", "NK": "2",
             "LAUNCHER": "srun", "OMP_THREADS": "4", "MEM": "1G", "CONSTRAINT": "haswell", "FIT_TIME": "00:00:01",
             "SCF_TIME": "00:00:02",
             "SMOKE_PH_TIME": "00:00:03", "ALLOW_FAILED": "1", "ALLOW_UNVERIFIED": "1"}  # a shell left over from other work
    assert set(shell) - {"PATH", "HOME", "STUB"} == set(T.CHAIN_SETTINGS)
    for name, value in shell.items():
        monkeypatch.setenv(name, value)
    code = T.main(["submit", "--dry-run", str(bench.work)] if dry_run else ["submit", str(bench.work)])
    assert code == 0, capfd.readouterr().err
    seen = [dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
            for path in bench.stub.glob("chain.env.*")]
    limits = ["06:00:00", "14:00:00", "14:00:00"]             # a real submit runs the chain's dry run of each first
    assert sorted(env["PH_TIME"] for env in seen) == sorted(limits if dry_run else limits * 2)
    assert sorted(env.get("DRY_RUN", "") for env in seen) == (["1"] * 3 if dry_run else [""] * 3 + ["1"] * 3)
    for env in seen:
        assert (env["CHAIN_MODE"], env["START_AT"], env["NK"], env["LAUNCHER"]) == ("full", "ph", "4", "mpirun -np 16")
        assert env["OMP_THREADS"] == "1" and env["CONSTRAINT"] == T.NODE_TYPE == "cascadelake"
        assert set(env) & set(T.CHAIN_SETTINGS) == {"CHAIN_MODE", "START_AT", "NK", "LAUNCHER", "PH_TIME", "OMP_THREADS",
                                                    "CONSTRAINT"} \
            | ({"DRY_RUN"} if "DRY_RUN" in env else set())
    assert bench.sbatch_lines() == (8 if dry_run else 20)     # the real submit went to sbatch in spite of the shell
    lines = [line for line in capfd.readouterr().out.splitlines() if line.startswith("sbatch ")] if dry_run \
        else bench.log("sbatch")[8:]
    assert len(lines) == 12 and all("OMP_NUM_THREADS=1 " in line and "--mem" not in line for line in lines)
    assert all("--constraint=cascadelake " in line and "haswell" not in line for line in lines)


@pytest.mark.parametrize("fault, said", [
    ("unprepared", "run prepare first"),
    ("loose", "is not the ph.in the run 'td' needs"),
    ("ground", "is missing or differs from"),
    ("ran", "already holds a phonon run"),
    ("ph0", "already holds a phonon run"),
])
def test_submit_refuses_a_folder_that_is_not_ready_and_sends_nothing(bench, fault, said):
    if fault != "unprepared":
        assert bench.run("prepare")[0] == 0
    td = bench.work / T.folder("td")
    if fault == "loose":                                      # the tight run would run under the old test
        (td / "run/ph.in").write_text((td / "run/ph.in").read_text().replace("1.0d-18", "1.0d-14"))
    elif fault == "ground":
        (td / "run/tmp" / f"{PREFIX}.a2Fsave").write_text("another fit\n")
    elif fault == "ran":
        (td / "run/ph.out").write_text("an earlier start\n")
    elif fault == "ph0":                                      # ph.x's scratch of a run whose ph.out is gone
        (td / "run/tmp/_ph0").mkdir()
    code, out, err = bench.run("submit")
    assert code == 1 and err.startswith("refusing: ") and said in err, (code, out, err)
    assert bench.sbatch_lines() == 8 and not (bench.work / f"{T.folder('r')}.ids").exists()


# --- check ----------------------------------------------------------------------------------------------------

def test_check_before_submit_cannot_judge(bench):
    assert bench.run("prepare")[0] == 0
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and ".ids is missing" in out


@pytest.mark.parametrize("repeat, tight, code, said", [
    ("within", "within", 0, "RESULT: CLOSES AND REPEATS: at tr2_ph = 1.0d-18 the two mixings agree within 0.1 cm-1, "
                            "and the unchanged run repeated zr6ga2ni-q3-d within 0.1 cm-1."),
    ("outside", "within", 1, "RESULT: CLOSES, DOES NOT REPEAT: at tr2_ph = 1.0d-18 the two mixings agree within "
                             "0.1 cm-1, and the unchanged run moved by more than 0.1 cm-1 from zr6ga2ni-q3-d."),
    ("within", "outside", 4, "RESULT: DOES NOT CLOSE, REPEATS: at tr2_ph = 1.0d-18 the two mixings still differ by "
                             "more than 0.1 cm-1, and the unchanged run repeated zr6ga2ni-q3-d within 0.1 cm-1."),
    ("outside", "outside", 4, "RESULT: DOES NOT CLOSE, DOES NOT REPEAT: at tr2_ph = 1.0d-18 the two mixings still "
                              "differ by more than 0.1 cm-1, and the unchanged run moved by more than 0.1 cm-1 from "
                              "zr6ga2ni-q3-d."),
])
def test_the_four_results(bench, repeat, tight, code, said):
    bench.ran(repeat, tight)
    got, out, err = bench.run("check")
    assert got == code and last(out).startswith(said), (got, out, err)
    assert last(out).endswith("No limit or rule is changed by this. The owner decides what follows")
    lines = out.splitlines()
    assert lines[0] == ("repeat (zr6ga2ni-q3-r): job 3008 COMPLETED after 03:05:00 on c026n02; ph.out says ph.x started "
                        "15Dec2026 21:3:5; 18 pieces converged in 54 iterations; alpha_mix 0.700; highest last "
                        "|ddv_scf|^2 4.000E-15, asked for 1.000E-14")
    assert lines[1].startswith("tight, default mixing (zr6ga2ni-q3-td): job 3012 COMPLETED") and \
        lines[1].endswith("alpha_mix 0.700; highest last |ddv_scf|^2 4.000E-19, asked for 1.000E-18")
    assert lines[2].startswith("tight, 0.3 mixing (zr6ga2ni-q3-ta): job 3016 COMPLETED") and "alpha_mix 0.300" in lines[2]
    assert lines[3] == ("earlier pair, zr6ga2ni-q3-a against zr6ga2ni-q3-d: 6 modes; worst difference 3.5823 cm-1 "
                        "(limit 0.1): OUTSIDE")
    moved = {"within": ("0.0200", "0.0200"), "outside": ("0.5000", "0.5000")}       # MOVED, as check prints it
    assert lines[4] == (f"repeat, zr6ga2ni-q3-r against zr6ga2ni-q3-d: 6 modes; worst difference {moved[repeat][0]} "
                        f"cm-1 (limit 0.1): {'within' if repeat == 'within' else 'OUTSIDE'}")
    assert lines[5] == (f"tight pair, zr6ga2ni-q3-td against zr6ga2ni-q3-ta: 6 modes; worst difference "
                        f"{moved[tight][1]} cm-1 (limit 0.1): {'within' if tight == 'within' else 'OUTSIDE'}")
    assert lines[6] == ("moved when the test was tightened, zr6ga2ni-q3-td against zr6ga2ni-q3-d: worst difference "
                        "1.5000 cm-1 (no limit applies)")
    assert lines[7].startswith("moved when the test was tightened, zr6ga2ni-q3-ta against zr6ga2ni-q3-a: worst "
                               "difference ") and lines[7].endswith(" cm-1 (no limit applies)")
    assert len(lines) == 9 and "lambda" not in out


@pytest.mark.parametrize("state", ["PENDING", "RUNNING", "COMPLETING"])
def test_check_waits_for_a_job_and_shows_what_can_be_compared_so_far(bench, state):
    bench.ran("outside", "outside")
    bench.state("ta", state, "00:10:00", "None assigned")
    code, out, _ = bench.run("check")
    assert code == 3 and last(out) == "RESULT: not yet: zr6ga2ni-q3-ta still queued or running"
    assert f"tight, 0.3 mixing (zr6ga2ni-q3-ta): job 3016 {state} after 00:10:00: waiting" in out
    assert "repeat, zr6ga2ni-q3-r against zr6ga2ni-q3-d: 6 modes; worst difference 0.5000" in out
    assert "tight pair" not in out and "zr6ga2ni-q3-ta against" not in out
    assert "moved when the test was tightened, zr6ga2ni-q3-td against zr6ga2ni-q3-d" in out


def test_an_ids_file_without_a_ph_job_number_cannot_judge(bench):
    bench.submitted()
    ids = bench.work / f"{T.folder('r')}.ids"
    ids.write_text("q2r 3009\nmatdyn 3010\nreport 3011\n")  # the ph line is gone
    code, out, _ = bench.run("check")
    assert code == 2 and last(out) == f"RESULT: cannot judge: {ids} gives no ph job number"
    assert bench.log("sacct") == []


def test_sacct_without_a_single_state_cannot_judge(bench):
    bench.submitted()
    code, out, _ = bench.run("check")
    assert code == 2 and "sacct gave no single state for job 3008" in last(out)
    assert any("-j 3008" in line and "--format=State,Elapsed,NodeList" in line for line in bench.log("sacct"))


def test_two_sacct_lines_for_one_job_cannot_judge(bench):
    bench.ran()
    (bench.stub / "sacct.3008").write_text("COMPLETED|03:05:00|c026n02\nCOMPLETED|03:05:00|c026n02\n")
    code, out, _ = bench.run("check")
    assert code == 2 and last(out) == ("RESULT: cannot judge: sacct gave no single state for job 3008 (status 0); "
                                       "try again in a minute")


def test_a_sacct_that_fails_cannot_judge_whatever_it_printed(bench):
    bench.ran()
    (bench.stub / "sacct").write_text('#!/bin/bash\necho "COMPLETED|03:05:00|c026n02"\nexit 1\n')
    code, out, _ = bench.run("check")
    assert code == 2 and last(out) == ("RESULT: cannot judge: sacct gave no single state for job 3008 (status 1); "
                                       "try again in a minute")


@pytest.mark.parametrize("key, fault, said", [
    ("r", "TIMEOUT", "the job ended TIMEOUT"),
    ("td", "CANCELLED by 1234", "the job ended CANCELLED"),
    ("ta", "no_convergence", "No convergence has been achieved"),
    ("td", "resumed", "kept 2 pieces from an earlier run"),
    ("td", "loose_test", "gives its convergence threshold as 1.000E-14, not 1.000E-18"),
    ("r", "tight_test", "gives its convergence threshold as 1.000E-18, not 1.000E-14"),
    ("ta", "above", "a piece's last |ddv_scf|^2 is 3.000E-18, above 1.000E-18"),
    ("td", "just_above", "a piece's last |ddv_scf|^2 is 1.001E-18, above 1.000E-18"),
    ("td", "one_above", "a piece's last |ddv_scf|^2 is 3.000E-18, above 1.000E-18"),
    ("ta", "default_mixing", "prints alpha_mix as [0.7], not 0.3 alone"),
    ("r", "other_mixing", "prints alpha_mix as [0.3], not 0.7 alone"),
    ("ta", "two_mixings", "prints alpha_mix as [0.3, 0.7], not 0.3 alone"),
    ("td", "two_starts", "starts of ph.x, not one"),
    ("r", "no_log", "holds no log of job 3008"),
    ("ta", "eight_processes", "gives the program, version, MPI processes, pools and threads per process as"),
    ("td", "four_threads", "('PHONON', '7.6', 4, 4, 4), and the two earlier runs as ('PHONON', '7.6', 4, 4, 1)"),
    ("td", "two_pools", "('PHONON', '7.6', 4, 2, 1), and the two earlier runs as ('PHONON', '7.6', 4, 4, 1)"),
    ("ta", "copied_from_a", "is byte for byte the ph.out of zr6ga2ni-q3-a"),
    ("r", "copied_from_d", "is byte for byte the ph.out of zr6ga2ni-q3-d"),
    ("ta", "copied_from_td", "is byte for byte the ph.out of zr6ga2ni-q3-td"),
    ("td", "another_ground", "is missing or differs from"),
    ("ta", "ph_in", "is not the ph.in the run 'ta' needs"),
    ("r", "another_q", "is not for the q-vector"),
    ("td", "no_elph", "has no files for q-point 3"),
    ("ta", "no_iterations", "1 of its pieces print no |ddv_scf|^2"),
    ("td", "another_dyn0", ".dyn0 is missing or differs from"),
    ("r", "another_log", "holds no log of job 3008"),
    ("r", "log_of_another_step", "holds no log of job 3008"),
    ("td", "no_header", "17 of 17 pieces with iterations converged, and the q-point has 18"),
])
def test_a_run_that_is_not_clean_gives_no_evidence(bench, key, fault, said):
    bench.ran()
    folder = bench.work / T.folder(key)
    if fault in ("TIMEOUT", "CANCELLED by 1234"):
        bench.state(key, fault)
    elif fault == "no_convergence":
        text = (folder / "run/ph.out").read_text()
        (folder / "run/ph.out").write_text(text.replace("     Convergence has been achieved ",
                                                        "     No convergence has been achieved ", 1))
    elif fault == "resumed":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], kept=2))
    elif fault == "loose_test":
        (folder / "run/ph.out").write_text(ph_out("1.0E-14", ALPHA[key], last=4e-19))
    elif fault == "tight_test":                               # a stricter test than the repeat was to ask for
        (folder / "run/ph.out").write_text(ph_out("1.0E-18", ALPHA[key], last=4e-19))
    elif fault == "two_mixings":                              # one iteration under the other mixing
        text = (folder / "run/ph.out").read_text()
        assert text.count("alpha_mix =  0.300") == 54
        (folder / "run/ph.out").write_text(text.replace("alpha_mix =  0.300", "alpha_mix =  0.700", 1))
    elif fault == "above":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], last=3e-18))
    elif fault == "just_above":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], last=1.001e-18))
    elif fault == "one_above":                                # the other seventeen pieces end below the threshold
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], last_of_first=3e-18))
    elif fault == "four_threads":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], threads=4))
    elif fault == "two_pools":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], pools=2))
    elif fault.startswith("copied_from_"):                    # the job ran and left its log; the outputs are another run's
        source = bench.work / T.folder(fault.split("_")[-1]) / "run"
        if fault in ("copied_from_a", "copied_from_d"):       # an earlier run's ph.out as a finished run's would be
            (source / "ph.out").write_text(ph_out("1.0E-14", 0.3 if fault == "copied_from_a" else 0.7))
        for name in ("ph.out", f"{PREFIX}.dyn3"):
            shutil.copy2(source / name, folder / "run" / name)
        shutil.rmtree(folder / "run/elph_dir")
        shutil.copytree(source / "elph_dir", folder / "run/elph_dir")
    elif fault == "default_mixing":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], 0.7))
    elif fault == "other_mixing":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], 0.3))
    elif fault == "two_starts":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], starts=2))
    elif fault == "no_log":
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{JOBS[key]}.err").unlink()
    elif fault == "eight_processes":
        (folder / "run/ph.out").write_text(ph_out(TR2[key], ALPHA[key], processes=8))
    elif fault == "another_ground":
        (folder / "run/tmp" / f"{PREFIX}.save/data-file-schema.xml").write_text("<qes:espresso>another</qes:espresso>\n")
    elif fault == "ph_in":
        (folder / "run/ph.in").write_text((folder / "run/ph.in").read_text().replace("nq3 = 4", "nq3 = 4\n    niter_ph = 60"))
    elif fault == "another_q":
        (folder / "run" / f"{PREFIX}.dyn3").write_text(TC.dyn(VECTORS[1], TD))
    elif fault == "no_elph":
        shutil.rmtree(folder / "run/elph_dir")
    elif fault == "no_iterations":                            # one piece "converged" with no iteration printed
        lines = (folder / "run/ph.out").read_text().splitlines()
        gone = [i for i, line in enumerate(lines) if "iter #" in line or "|ddv_scf|^2" in line][-6:]
        (folder / "run/ph.out").write_text("\n".join(line for i, line in enumerate(lines) if i not in gone) + "\n")
    elif fault == "another_dyn0":                             # ph.x's list of q-points is not the base's
        dyn0 = folder / "run" / f"{PREFIX}.dyn0"
        dyn0.write_text(dyn0.read_text() + "   0.000000000000000E+00   0.000000000000000E+00   0.250000000000000E+00\n")
    elif fault == "another_log":                              # a log of some other ph job, and none of this one
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{JOBS[key]}.err").rename(folder / "logs" / f"rtsc-{PREFIX}-ph.2999.err")
    elif fault == "log_of_another_step":                      # the number is right and the step is not ph
        (folder / "logs" / f"rtsc-{PREFIX}-ph.{JOBS[key]}.err").rename(folder / "logs" / f"rtsc-{PREFIX}-q2r.{JOBS[key]}.err")
    elif fault == "no_header":                                # one piece's iterations run on from the piece before
        lines = (folder / "run/ph.out").read_text().splitlines()
        gone = max(i for i, line in enumerate(lines) if "Representation #" in line)
        (folder / "run/ph.out").write_text("\n".join(line for i, line in enumerate(lines) if i != gone) + "\n")
    code, out, _ = bench.run("check")
    # two runs that hold one ph.out are both refused: which of them wrote it cannot be told from the files
    without = "zr6ga2ni-q3-td, zr6ga2ni-q3-ta" if fault == "copied_from_td" else f"zr6ga2ni-q3-{key}"
    assert code == 5 and last(out) == f"RESULT: no evidence from {without}. The owner decides what follows", out
    assert said in out
    assert ("repeat, zr6ga2ni-q3-r against" in out) == (key != "r")          # the other comparisons are still shown
    assert ("tight pair, " in out) == (key == "r")


def test_no_evidence_is_said_only_when_nothing_is_still_running(bench):
    bench.ran()
    bench.state("r", "FAILED")
    bench.state("ta", "RUNNING", "01:00:00")
    code, out, _ = bench.run("check")
    assert code == 3 and last(out) == "RESULT: not yet: zr6ga2ni-q3-ta still queued or running"
    assert "repeat (zr6ga2ni-q3-r): job 3008 FAILED after 03:05:00 on c026n02: no evidence: the job ended FAILED" in out


@pytest.mark.parametrize("fault, said", [
    ("d_dyn", "now differ by 3.6823 cm-1 at their worst mode, not by the 3.5823 of 2026-12-15"),
    ("a_gone", "is not a file"),
    ("setups", "give their program, version, MPI processes, pools and threads per process as"),
    ("threads", "per process as ('PHONON', '7.6', 4, 4, 1) and ('PHONON', '7.6', 4, 4, 4)"),
    ("a_ph_in", "more than the mixing"),
])
def test_the_two_earlier_runs_must_be_what_they_were(bench, fault, said):
    bench.ran()
    if fault == "d_dyn":
        (bench.work / T.folder("d") / "run" / f"{PREFIX}.dyn3").write_text(TC.dyn(VECTORS[2], D3[:-1] + [D3[-1] - 0.1]))
    elif fault == "a_gone":
        (bench.work / T.folder("a") / "run" / f"{PREFIX}.dyn3").unlink()
    elif fault == "setups":
        path = bench.work / T.folder("d") / "run/ph.out"
        path.write_text(TJ.ph_out([TJ.section(VECTORS[2], PIECES)], processes=8))
    elif fault == "threads":
        path = bench.work / T.folder("d") / "run/ph.out"
        text = path.read_text()
        assert text.count("Threads/MPI process:                     1") == 1
        path.write_text(text.replace("Threads/MPI process:                     1", "Threads/MPI process:                     4"))
    elif fault == "a_ph_in":
        path = bench.work / T.folder("a") / "run/ph.in"
        path.write_text(path.read_text().replace("nmix_ph  = 8", "nmix_ph  = 4"))
    code, out, _ = bench.run("check")
    assert code == 2 and last(out).startswith("RESULT: cannot judge: ") and said in last(out), out
    assert len(out.splitlines()) == 1                         # nothing of the three runs is shown


def test_a_last_error_that_prints_as_the_threshold_itself_is_evidence(bench):
    """ph.x prints three decimals, so 9.9996E-19, which it takes as converged, prints as 1.000E-18."""
    bench.ran()
    bench.end("td", TD, last=9.9996e-19)
    code, out, _ = bench.run("check")
    assert code == 0 and "highest last |ddv_scf|^2 1.000E-18, asked for 1.000E-18" in out.splitlines()[1], out


def test_a_ph_out_without_a_threads_line_is_compared_as_one_that_states_none(bench):
    """A build without OpenMP prints no such line: runs that all lack it agree, and one that has it does not."""
    bench.ran()
    for key in ("a", "d") + KEYS:
        path = bench.work / T.folder(key) / "run/ph.out"
        lines = [line for line in path.read_text().splitlines() if "Threads/MPI process" not in line]
        path.write_text("\n".join(lines) + ("\n" if key in KEYS else f"\n     run {key}\n"))
    assert bench.run("check")[0] == 0
    bench.end("td", TD)                                       # this one states its threads again
    code, out, _ = bench.run("check")
    assert code == 5 and "('PHONON', '7.6', 4, 4, 1), and the two earlier runs as ('PHONON', '7.6', 4, 4, None)" in out


def test_a_repeat_that_writes_the_same_file_is_within_and_is_said_to_be_the_same(bench):
    bench.ran()
    shutil.copy2(bench.work / T.folder("d") / "run" / f"{PREFIX}.dyn3", bench.work / T.folder("r") / "run" / f"{PREFIX}.dyn3")
    code, out, _ = bench.run("check")
    assert code == 0 and ("repeat, zr6ga2ni-q3-r against zr6ga2ni-q3-d: 6 modes; worst difference 0.0000 cm-1 "
                          "(limit 0.1): within; the two files are byte for byte the same") in out


def test_a_difference_equal_to_the_limit_is_within_it(bench):
    bench.ran()
    bench.end("ta", [f + 0.1 for f in TD])
    code, out, _ = bench.run("check")
    assert code == 0 and "worst difference 0.1000 cm-1 (limit 0.1): within" in out
    bench.end("ta", [f + 0.1001 for f in TD])
    code, out, _ = bench.run("check")
    assert code == 4 and "worst difference 0.1001 cm-1 (limit 0.1): OUTSIDE" in out


def test_modes_adds_the_two_tables_and_the_result_stays_last(bench):
    bench.ran("within", "outside")
    plain = bench.run("check")
    code, out, _ = bench.run("check", "--modes")
    assert code == plain[0] == 4 and last(out) == last(plain[1]) and last(out).startswith("RESULT: DOES NOT CLOSE, REPEATS")
    added = [line for line in out.splitlines() if line not in plain[1].splitlines()]
    assert sum(line.startswith(" mode ") for line in added) == 2
    assert sum(line.endswith("<-- over 0.1") for line in added) == 6          # every mode of the tight pair moved by 0.5
    assert f"second: {bench.work / T.folder('ta') / 'run' / (PREFIX + '.dyn3')}" in out
    assert "    6   199.0000   199.5000    +0.5000  <-- over 0.1" in out


def test_check_changes_nothing_on_disk(bench):
    bench.ran()
    before = snapshot(bench.work)
    assert bench.run("check", "--modes")[0] == 0
    assert snapshot(bench.work) == before


def test_check_reads_no_coupling_value(bench):
    """It runs to its verdict with every coupling file emptied of all but the line that names its q-vector."""
    bench.ran()
    for key in ("a", "d") + KEYS:
        for path in (bench.work / T.folder(key) / "run/elph_dir").glob("*"):
            lines = path.read_text().splitlines()
            kept = lines[:1] if path.name.startswith("elph.inp_lambda.") else \
                [line for line in lines if J.Q_IN_DYN.search(line)][:1]
            assert len(kept) == 1
            path.write_text(kept[0] + "\n")
        (bench.work / T.folder(key) / "run/lambda").unlink(missing_ok=True)
    code, out, _ = bench.run("check")
    assert code == 0 and "lambda" not in out and "omega" not in out


def test_a_fault_of_the_tool_is_not_a_verdict(bench, monkeypatch, capsys):
    bench.ran()
    monkeypatch.setenv("PATH", f"{bench.stub}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("STUB", str(bench.stub))
    monkeypatch.setattr(T, "judged", lambda name, result: 1 / 0)
    assert T.main(["check", str(bench.work)]) == 6
    assert capsys.readouterr().out.splitlines()[-1] == "RESULT: this tool failed (traceback above); no verdict"


@pytest.mark.parametrize("arguments", [["prepare", "--dry-run"], ["check", "--dry-run"], ["submit", "--modes"],
                                       ["prepare", "--modes"], ["judge"]])
def test_an_option_given_to_the_wrong_step_is_a_usage_error(bench, arguments):
    done = subprocess.run([sys.executable, str(SCRIPT), *arguments, str(bench.work)], capture_output=True, text=True)
    assert done.returncode == 2 and done.stdout == "" and "usage:" in done.stderr
    assert not (bench.work / T.folder("r")).exists()


# --- the script itself ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("step", ["prepare", "submit", "check"])
def test_a_folder_that_is_not_there_is_a_usage_error(bench, step):
    done = subprocess.run([sys.executable, str(SCRIPT), step, str(bench.work / "nowhere")], capture_output=True, text=True)
    assert done.returncode == 2 and done.stdout == "" and "is not a folder" in done.stderr


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "os", "re", "shlex", "subprocess", "sys", "traceback", "pathlib", "compare_phonon_runs",
                         "join_phonon_q_points", "mixing_check", "phonon_convergence_table", "phonon_mode_table"}


def test_the_rules_are_the_ones_written_down_before_the_runs():
    """The runs, their settings, the limits and the four results stand in the rules' own sentences of the plan."""
    assert T.N == 3 and T.EARLIER_WORST == "3.5823" and T.compare.FREQUENCY_LIMIT_CM1 == 0.1
    assert T.RUNS == {"r": ("repeat", False, "1.0d-14", 0.7, "06:00:00"),
                      "td": ("tight, default mixing", False, "1.0d-18", 0.7, "14:00:00"),
                      "ta": ("tight, 0.3 mixing", True, "1.0d-18", 0.3, "14:00:00")}
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    heading = "## Stopping-test runs of q-point 3, 2026-12-15"
    assert plan.count(heading) == 1
    section = plan.split(heading)[1].split("\n## ")[0]
    assert "scripts/hpc/threshold_check.py" in section
    rules_heading = "### The rules, written before any of the three was submitted"
    assert section.count(rules_heading) == 1
    rules = " ".join(section.split(rules_heading)[1].split("\n### ")[0].split())     # line breaks do not matter
    limit, worst, (loose, tight) = T.compare.FREQUENCY_LIMIT_CM1, T.EARLIER_WORST, (T.LOOSE, T.TIGHT)
    for needed in (
            f"| `{T.folder('r')}` | `{T.folder('d')}`'s, byte for byte | default | `{loose}` |",
            f"| `{T.folder('td')}` | `{T.folder('d')}`'s with its `tr2_ph` line changed | default | `{tight}` |",
            f"| `{T.folder('ta')}` | `{T.folder('a')}`'s with its `tr2_ph` line changed | `alpha_mix(1) = 0.3`, "
            f"`nmix_ph = 8` | `{tight}` |",
            f"The tight runs set `tr2_ph = {tight}`, ten thousand times tighter than `{loose}`; nothing else in their "
            "`ph.in` differs from the run they are set against.",
            f"Each runs as the chain's `ph` step with {T.TASKS} MPI processes, {T.POOLS} pools and one thread for each "
            f"process, as the `-a` and `-d` runs did, with a time limit of **{T.RUNS['r'][4]}** for the repeat and "
            f"**{T.RUNS['td'][4]}** for each tight run.",
            f"within **{limit} cm⁻¹** is within, and a difference equal to the limit counts as within it.",
            f"- **The repeat:** `{T.folder('r')}` against `{T.folder('d')}`.",
            f"- **The tight pair:** `{T.folder('td')}` against `{T.folder('ta')}`.",
            f"- **With no limit on them:** `{T.folder('td')}` against `{T.folder('d')}`, and `{T.folder('ta')}` against "
            f"`{T.folder('a')}`: how far each mixing moved when the test was tightened.",
            f"Unless their worst difference still prints as **{worst} cm⁻¹**, and their `ph.out` files name one "
            "program version, one number of MPI processes, one number of pools and one number of threads for each "
            "process, nothing is judged.",
            "A result is given only when all three runs are evidence.",
            "- **CLOSES AND REPEATS:** the tight pair is within the limit and so is the repeat.",
            "- **CLOSES, DOES NOT REPEAT:** the tight pair is within the limit and the repeat is not.",
            "- **DOES NOT CLOSE, REPEATS:** the tight pair is outside the limit and the repeat is within it.",
            "- **DOES NOT CLOSE, DOES NOT REPEAT:** both are outside.",
            "- **No limit or rule is changed by any of the four.**"):
        assert needed in rules, needed
    assert hashlib.sha256(rules.encode("utf-8")).hexdigest() == RULES_SHA256, (
        "the rules subsection of docs/hazel-candidates.md is not the text this test holds the SHA-256 of. Its item 5 "
        "says that no sentence of it changes without a change to this test: put the new hash in RULES_SHA256 only if "
        "none of the three runs has been submitted, and say so in the commit")
    assert T.RUNS["td"][4] == T.RUNS["ta"][4] and fortran_ratio(loose, tight) == 10000
    source = SCRIPT.read_text(encoding="utf-8")
    assert hashlib.sha256(source.encode("utf-8")).hexdigest() == SCRIPT_SHA256, (
        "scripts/hpc/threshold_check.py is not the text this test holds the SHA-256 of. Item 5 of the rules in "
        "docs/hazel-candidates.md says how it may change: before any of the three runs is submitted, in a commit that "
        "says so; after that, only to correct a fault, in a commit that names it. Put the new hash in SCRIPT_SHA256 "
        "in that commit")
    for option in ("--limit", "--tol", "--tr2", "--threshold"):
        assert option not in source
    for result in ("CLOSES", " AND REPEATS", ", DOES NOT REPEAT", "DOES NOT CLOSE, "):
        assert result in source


def fortran_ratio(loose, tight):
    return round(T.fortran(loose) / T.fortran(tight))
