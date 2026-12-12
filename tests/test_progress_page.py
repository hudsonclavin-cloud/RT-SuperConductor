"""scripts/hpc/progress_page.py: what it reads from ph.out and squeue, the warnings it raises, and the page it writes.

The two fixtures under tests/fixtures/progress_page/ are real ph.x 7.6 outputs from this container, on aluminium
(not a candidate) with the settings of the Zr6Ga2Ni chain that bear on the patterns: ldisp with several q-points,
fildvscf, electron_phonon='interpolated', tr2_ph 1e-14 (F32). The second was stopped on purpose with niter_ph=3,
start_q=last_q=2, alpha_mix(1)=0.3 and nmix_ph=8, so the text ph.x prints when a piece fails is real too. The
driver's own "rc=" lines were cut from both. Everything else here is built from those formats.
"""

import ast
import importlib.util
import math
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/hpc/progress_page.py"
FIX = ROOT / "tests/fixtures/progress_page"

_spec = importlib.util.spec_from_file_location("progress_page", SCRIPT)
pp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pp)

QLIST = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.5790552), (0.0, 0.5, 0.0), (0.0, 0.5, 0.5790552), (0.5, 0.5, 0.0),
         (0.5, 0.5, 0.5790552)]


def head(nq=6):
    rows = "\n".join(f"{n:8d} {x:13.9f} {y:13.9f} {z:13.9f}" for n, (x, y, z) in enumerate(QLIST[:nq], 1))
    return (f"\n     Program PHONON v.7.6 starts on 10Dec2026 at 12: 0: 0 \n\n"
            f"     Dynamical matrices for ( 2, 2, 4)  uniform grid of q-points\n"
            f"     ({nq:4d} q-points):\n       N         xq(1)         xq(2)         xq(3) \n{rows}\n")


def q_block(index, n_irr, pieces, statuses=None, bands=True):
    """pieces: list of (ddv values, seconds per iteration, final status); elapsed time runs on across calls."""
    x, y, z = QLIST[index - 1]
    out = [f"     Calculation of q = {x:12.7f}{y:12.7f}{z:12.7f}"]
    if bands and index != 1:
        out += ["     Band Structure Calculation", "     End of band structure calculation"]
    out += ["     convergence threshold     =      1.0E-14", "",
            f"     There are {n_irr:4d} irreducible representations", ""]
    for r in range(1, n_irr + 1):
        out.append(f"     Representation {r:5d}      1 modes -  {(statuses or {}).get(r, 'To be done')}")
    for rep, (ddvs, dt, status) in enumerate(pieces, 1):
        out += ["", f"     Representation # {rep:3d} mode # {rep:3d}", "", "     Self-consistent Calculation", ""]
        for k, v in enumerate(ddvs, 1):
            q_block.t += dt
            out.append(f"      iter # {k:3d} total cpu time : {q_block.t:8.1f} secs   av.it.: {8.0:5.1f}")
            out.append(f"      thresh= 1.000E-02 alpha_mix = {0.3:6.3f} |ddv_scf|^2 = {v:10.3E}")
            out.append("")
        if status == "converged":
            out += ["     End of self-consistent calculation", "", "     Convergence has been achieved "]
        elif status == "failed":
            out += ["     End of self-consistent calculation", "", "     No convergence has been achieved "]
    return "\n".join(out) + "\n"


q_block.t = 0.0


def falling(n, start=1e-3, factor=0.1):
    return [start * factor ** k for k in range(n)]


def bounded_sleep(record, limit=10):
    """A stand-in for time.sleep that fails the test, rather than spinning, if a loop does not stop."""
    def sleep(seconds):
        record.append(seconds)
        if len(record) > limit:
            raise AssertionError(f"the --every loop did not stop after {limit} rounds")
    return sleep


class FakeSqueue:
    """A squeue on PATH that prints fixed rows, as `squeue -h -u USER -o %i|%j|%T|%M|%L|%R|%Z` would."""

    def __init__(self, rows):
        self.dir = tempfile.mkdtemp()
        exe = Path(self.dir) / "squeue"
        body = "".join(f"printf '%s\\n' '{r}'\n" for r in rows)
        exe.write_text("#!/bin/sh\n" + body)
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        self.old = os.environ.get("PATH", "")

    def __enter__(self):
        os.environ["PATH"] = self.dir + os.pathsep + self.old
        return self

    def __exit__(self, *exc):
        os.environ["PATH"] = self.old
        shutil.rmtree(self.dir, ignore_errors=True)


class RunDir:
    """A chain-style run directory: RUN/run/ph.out (and ph.in)."""

    def __init__(self, ph_out, ph_in=None, name="zr6ga2ni-test"):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / name
        self.work = self.path / "run"
        self.work.mkdir(parents=True)
        (self.work / "ph.out").write_text(ph_out)
        if ph_in is not None:
            (self.work / "ph.in").write_text(ph_in)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.tmp.cleanup()


class RealOutputs(unittest.TestCase):
    def test_full_ldisp_run(self):
        ph = pp.parse_ph_out((FIX / "al_ldisp.ph.out.txt").read_text())
        self.assertEqual(ph.nq, 3)
        self.assertEqual([q.index for q in ph.qpoints], [1, 2, 3])
        self.assertEqual([q.n_irr for q in ph.qpoints], [1, 2, 2])
        self.assertEqual([q.in_scope for q in ph.qpoints], [1, 2, 2])
        self.assertEqual([q.converged for q in ph.qpoints], [1, 2, 2])
        self.assertEqual(ph.threshold, 1e-14)
        self.assertTrue(ph.job_done)
        self.assertFalse(ph.failed)
        self.assertTrue(ph.qpoints[1].bands_done)
        for q in ph.qpoints:
            for p in q.pieces:
                self.assertEqual(p.status, "converged")
                self.assertEqual(len(p.ddv), len(p.elapsed))
                self.assertGreater(len(p.ddv), 0)
                self.assertEqual(p.alpha_mix, 0.7)
                self.assertEqual(p.elapsed, sorted(p.elapsed))

    def test_failed_run(self):
        ph = pp.parse_ph_out((FIX / "al_niter3_failed.ph.out.txt").read_text())
        self.assertTrue(ph.failed)
        self.assertTrue(ph.job_done, "ph.x prints JOB DONE after giving up, so JOB DONE alone is not success")
        self.assertEqual([q.index for q in ph.qpoints], [2])
        piece = ph.current_piece
        self.assertEqual((piece.status, len(piece.ddv), piece.alpha_mix), ("failed", 3, 0.3))
        with RunDir((FIX / "al_niter3_failed.ph.out.txt").read_text(),
                    (FIX / "al_niter3_failed.ph.in").read_text()) as rd:
            s = pp.summarize(rd.path, jobs=None)
        self.assertEqual(s["state"], "stopped")
        self.assertEqual(s["scope"], (2, 2))
        self.assertIn("No convergence has been achieved", s["warnings"][0][1])

    def test_page_and_text_hold_no_frequencies_or_coupling(self):
        text = (FIX / "al_ldisp.ph.out.txt").read_text()
        values = [ln.split("=")[1].split()[0] for ln in text.splitlines() if ln.strip().startswith("freq (")]
        values += [ln.split("=")[1].split()[0] for ln in text.splitlines() if ln.strip().startswith("lambda(")]
        values = {v for v in values if len(v.replace("0", "").replace(".", "")) >= 3}  # skip 0.0000 and the like
        self.assertTrue(values, "the fixture should hold frequency and lambda lines to test against")
        with RunDir(text, (FIX / "al_ldisp.ph.in").read_text()) as rd:
            s = pp.summarize(rd.path, jobs=None)
            page = pp.render_html([s])
            txt = pp.render_text([s])
        for v in values:
            self.assertFalse(v in page, v)
            self.assertFalse(v in txt, v)
        for word in ("freq (", "lambda(", "gamma=", "[THz]", "[cm-1]", "Diagonalizing"):   # ph.x's own forms
            self.assertFalse(word in page, word)
            self.assertFalse(word in txt, word)


class Divergence(unittest.TestCase):
    def rising(self, best_at, since, ratio):
        vals = falling(best_at + 1, 1e-3, 0.1)
        best = vals[-1]
        for k in range(1, since + 1):
            vals.append(best * ratio ** (k / since))
        return vals

    def test_boundaries(self):
        self.assertIsNone(pp.divergence(self.rising(5, pp.DIVERGE_AFTER - 1, 1e4)))
        self.assertIsNone(pp.divergence(self.rising(5, pp.DIVERGE_AFTER, pp.DIVERGE_RATIO * 0.99)))
        self.assertIsNotNone(pp.divergence(self.rising(5, pp.DIVERGE_AFTER, pp.DIVERGE_RATIO)))
        self.assertIsNotNone(pp.divergence([1e-3, 1e-6, math.inf]))
        self.assertIsNotNone(pp.divergence([1e-3, 1e-6, float("nan")]))
        self.assertIsNone(pp.divergence([]))

    def test_healthy_shapes_stay_quiet(self):
        noisy = []
        v = 1e-3
        for k in range(80):              # falls, with a tenfold bump every seventh step
            v *= 0.6
            noisy.append(v * (10 if k % 7 == 6 else 1))
        self.assertIsNone(pp.divergence(noisy))
        plateau = [1e-9 * (1.5 if k % 2 else 1.0) for k in range(100)]   # stuck, but not climbing
        self.assertIsNone(pp.divergence(plateau))

    def test_a_climb_that_alternates_is_not_missed(self):
        # lowest 1e-13, then twelve values alternating between 1e-10 and 1e-12, ending on a low one
        vals = falling(11, 1e-3, 0.1)[:10] + [1e-13] + [1e-10 if k % 2 == 0 else 1e-12 for k in range(12)]
        self.assertEqual(vals[-1], 1e-12)
        self.assertIsNotNone(pp.divergence(vals))
        self.assertIsNotNone(pp.divergence(vals[:-1]))

    def test_benchmark_failure_is_flagged_long_before_ph_x_gave_up(self):
        # Zr6Ga2Ni (exempt), ph job 2524443 (no pools), q-point 2, piece 1, 2026-12-10: |ddv_scf|^2 at every
        # 15th iteration and at iterations 148 and 150, as the owner read it from ph.out on Hazel (recorded in
        # docs/hazel-runbook.md, "Live progress page"), joined log-linearly in between. ph.x printed "No
        # convergence" after iteration 150.
        samples = {1: 2.4e-3, 16: 4.8e-9, 31: 1.5e-13, 46: 1.6e-11, 61: 3.1e-10, 76: 3.0e-8, 91: 3.9e-7,
                   106: 4.7e-4, 121: 3.9e-3, 136: 0.22, 148: 19.0, 150: 1.39}
        its = sorted(samples)
        vals = []
        for a, b in zip(its, its[1:]):
            for k in range(a, b):
                f = (k - a) / (b - a)
                vals.append(10 ** ((1 - f) * math.log10(samples[a]) + f * math.log10(samples[b])))
        vals.append(samples[150])
        first = next(k for k in range(1, len(vals) + 1) if pp.divergence(vals[:k]))
        self.assertLessEqual(first, 50)
        self.assertGreater(first, 31)


class Summaries(unittest.TestCase):
    def setUp(self):
        q_block.t = 0.0

    def running_text(self, current, n_done_q2=3, dt=300.0):
        return (head() + q_block(1, 4, [(falling(6), 50.0, "converged")] * 4)
                + q_block(2, 18, [(falling(8), dt, "converged")] * n_done_q2 + [(current, dt, "running")]))

    def test_running_with_jobs(self):
        text = self.running_text(falling(5))
        with RunDir(text, "&inputph\n start_q = 2\n last_q = 2\n/\n") as rd:
            rows = [f"2589414|rtsc-zr6ga2ni-ph|RUNNING|2:05:12|0:54:48|c021n04|{rd.work}",
                    f"2589415|rtsc-zr6ga2ni-q2r|PENDING|0:00|20:00|(Dependency)|{rd.work}",
                    "999|other-job|RUNNING|1:00|1:00:00|c001|/elsewhere/run"]
            with FakeSqueue(rows):
                jobs = pp.squeue_jobs("someone")
            s = pp.summarize(rd.path, jobs, now=time.time())
            self.assertEqual([j["id"] for j in s["jobs"]], ["2589414", "2589415"])
            self.assertEqual([j["reason"] for j in s["jobs"]], ["c021n04", "Dependency"])
            self.assertEqual(s["state"], "running")
            self.assertEqual((s["q"].index, s["q"].converged, s["q"].in_scope), (2, 3, 18))
            self.assertEqual(s["scope"], (2, 2))
            self.assertEqual(s["median_piece"], 8 * 300.0)
            self.assertIn("3 finished pieces at this q-point", s["median_basis"])
            # 14 pieces after this one, plus what is left of this one: well over the 0:54:48 left
            self.assertTrue(any(m.startswith("Behind") for _, m in s["warnings"]))
            self.assertFalse(any(m.startswith("Diverging") for _, m in s["warnings"]))
            page = pp.render_html([s])
        self.assertIn("2589414", page)
        self.assertIn('http-equiv="refresh"', page)

    def test_diverging_piece_marks_the_card(self):
        vals = falling(8) + [falling(8)[-1] * 10 ** (k / 4) for k in range(1, 13)]
        with RunDir(self.running_text(vals)) as rd:
            s = pp.summarize(rd.path, jobs=[{"id": "1", "name": "rtsc-x-ph", "state": "RUNNING", "used": "1:00",
                                             "left": "3-00:00:00", "reason": "c1", "workdir": str(rd.work)}])
        self.assertTrue(s["warnings"][0][1].startswith("Diverging"))
        card = pp.render_card(s)
        self.assertIn('class="card bad"', card)
        self.assertIn('class="warn lvl-bad"', card)
        css_rules = [r.split("{")[0].strip() for r in pp.CSS.split("}") if "{" in r]
        self.assertNotIn(".warn.warn", css_rules, "that selector matches every warning box")

    def test_quiet_and_not_running(self):
        with RunDir(self.running_text(falling(4))) as rd:
            old = time.time() - 3 * 3600
            os.utime(rd.work / "ph.out", (old, old))
            job = {"id": "1", "name": "rtsc-x-ph", "state": "RUNNING", "used": "5:00:00", "left": "3-00:00:00",
                   "reason": "c1", "workdir": str(rd.work)}
            s = pp.summarize(rd.path, jobs=[job])
            self.assertTrue(any(m.startswith("Quiet") for _, m in s["warnings"]))
            s = pp.summarize(rd.path, jobs=[])
            self.assertEqual(s["state"], "not running")
            self.assertEqual(s["warnings"][0][0], "bad")

    def test_time_left_during_the_band_structure_step(self):
        # q-point 2 of 6 has started but has not printed its pieces yet: the estimate must not drop to zero
        text = (head() + q_block(1, 4, [(falling(5), 100.0, "converged")] * 4)
                + "     Calculation of q =    0.0000000   0.0000000   0.5790552\n")
        with RunDir(text) as rd:
            job = {"id": "1", "name": "rtsc-x-ph", "state": "RUNNING", "used": "1:00:00", "left": "10:00",
                   "reason": "c1", "workdir": str(rd.work)}
            s = pp.summarize(rd.path, jobs=[job])
        self.assertGreater(s["eta"], 5 * 4 * 500.0 - 1)      # 5 q-points of 4 pieces of 500 s each
        self.assertTrue(any(m.startswith("Behind") for _, m in s["warnings"]))

    def test_dependants_of_a_stopped_ph_do_not_hold_the_page(self):
        # ph timed out (no JOB DONE, not in the queue); q2r, matdyn and report wait on it with afterok for ever
        with RunDir(self.running_text(falling(4))) as rd:
            jobs = [{"id": str(n), "name": f"rtsc-x-{step}", "state": "PENDING", "used": "0:00", "left": "20:00",
                     "reason": "Dependency", "workdir": str(rd.work)} for n, step in ((7, "q2r"), (8, "matdyn"))]
            s = pp.summarize(rd.path, jobs=jobs)
        self.assertEqual(s["state"], "not running")
        self.assertEqual(s["live_jobs"], [])
        self.assertTrue(any("7 8" in m and "scancel" in m for _, m in s["warnings"]))
        saved = (pp.squeue_jobs, pp.time.sleep)
        pp.squeue_jobs = lambda user=None: jobs
        pp.time.sleep = bounded_sleep([])
        try:
            with RunDir(self.running_text(falling(4))) as rd2, tempfile.TemporaryDirectory() as tmp:
                for j in jobs:
                    j["workdir"] = str(rd2.work)
                self.assertEqual(pp.main(["--every", "60", "--out", str(Path(tmp) / "p.html"), str(rd2.path)]), 0)
        finally:
            pp.squeue_jobs, pp.time.sleep = saved
        # before ph.out exists: a job whose dependency failed
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "r"
            (run / "run").mkdir(parents=True)
            job = {"id": "9", "name": "rtsc-x-ph", "state": "PENDING", "used": "0:00", "left": "1:00:00",
                   "reason": "DependencyNeverSatisfied", "workdir": str(run / "run")}
            s = pp.summarize(run, jobs=[job])
        self.assertEqual(s["live_jobs"], [])
        self.assertTrue(any("9" in m and "scancel" in m for _, m in s["warnings"]))

    def test_a_queued_ph_job_makes_an_old_ph_out_stale(self):
        # ph stopped with "No convergence"; the owner fixed ph.in and resubmitted in the same run directory
        text = (head() + q_block(1, 2, [(falling(5), 10.0, "converged")] * 2)
                + q_block(2, 2, [(falling(4), 10.0, "failed")]) + "   JOB DONE.\n")
        with RunDir(text) as rd:
            jobs = [{"id": "201", "name": "rtsc-x-ph", "state": "PENDING", "used": "0:00", "left": "4-00:00:00",
                     "reason": "Priority", "workdir": str(rd.work)},
                    {"id": "202", "name": "rtsc-x-q2r", "state": "PENDING", "used": "0:00", "left": "20:00",
                     "reason": "Dependency", "workdir": str(rd.work)}]
            s = pp.summarize(rd.path, jobs=jobs)
            self.assertEqual(s["state"], "pending")
            self.assertEqual(s["live_jobs"], jobs)
            self.assertFalse(any("never start" in m or m.startswith("Stopped") for _, m in s["warnings"]))
            self.assertTrue(any("earlier attempt" in m for _, m in s["warnings"]))
            self.assertIsNone(s["eta"])
            # the same ph.out with no ph job queued: stopped, and the leftover q2r will never start
            s = pp.summarize(rd.path, jobs=jobs[1:])
            self.assertEqual(s["state"], "stopped")
            self.assertTrue(s["warnings"][0][1].startswith("Stopped"))
            self.assertTrue(any("202" in m and "scancel" in m for _, m in s["warnings"]))
            # and while that ph job runs, its own ph.out is read (here, a fresh failure)
            running = [dict(jobs[0], state="RUNNING", reason="c1")]
            self.assertEqual(pp.summarize(rd.path, jobs=running)["state"], "stopped")

    def test_a_failure_further_up_the_chain_dooms_every_job_after_it(self):
        def job(n, step, reason, state="PENDING"):
            return {"id": str(n), "name": f"rtsc-x-{step}", "state": state, "used": "0:00", "left": "1:00:00",
                    "reason": reason, "workdir": str(rd.work)}
        # (i) scf failed before ph.out exists: Slurm very likely marks ph only (not yet seen on Hazel), and q2r,
        # matdyn and report show plain Dependency
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "r"
            (run / "run").mkdir(parents=True)

            class rd:
                work = run / "run"
            jobs = [job(11, "ph", "DependencyNeverSatisfied"), job(12, "q2r", "Dependency"),
                    job(13, "matdyn", "Dependency"), job(14, "report", "Dependency")]
            s = pp.summarize(run, jobs=jobs)
            self.assertEqual(s["live_jobs"], [])
            self.assertTrue(any("11 12 13 14" in m and "scancel" in m for _, m in s["warnings"]))
            # control: while scf still runs, the plain Dependency jobs are alive
            s = pp.summarize(run, jobs=[job(10, "scf", "c1", "RUNNING"), job(11, "ph", "Dependency")])
            self.assertEqual(len(s["live_jobs"]), 2)
            self.assertFalse(s["warnings"])
        # (ii) ph finished, then q2r failed: matdyn is marked, report is not
        with RunDir(head(1) + q_block(1, 1, [(falling(3), 1.0, "converged")]) + "   JOB DONE.\n") as rd:
            s = pp.summarize(rd.path, jobs=[job(23, "matdyn", "DependencyNeverSatisfied"),
                                            job(24, "report", "Dependency")])
            self.assertEqual((s["state"], s["live_jobs"]), ("finished", []))
            self.assertTrue(any("23 24" in m for _, m in s["warnings"]))
        # (iii) a resubmitted ph waits on a job that failed: the old ph.out is not "about to be replaced"
        text = head() + q_block(1, 2, [(falling(4), 10.0, "failed")]) + "   JOB DONE.\n"
        with RunDir(text) as rd:
            s = pp.summarize(rd.path, jobs=[job(31, "ph", "DependencyNeverSatisfied"), job(32, "q2r", "Dependency")])
            self.assertEqual((s["state"], s["live_jobs"]), ("stopped", []))
            self.assertFalse(any("earlier attempt" in m for _, m in s["warnings"]))
            self.assertTrue(any("31 32" in m for _, m in s["warnings"]))
        # (iv) an earlier chain's leftovers beside a resubmitted chain whose ph has just succeeded: the new chain's
        # q2r, matdyn and report may show plain Dependency until Slurm's next pass, so only job 5 is named
        with RunDir(head(1) + q_block(1, 1, [(falling(3), 1.0, "converged")]) + "   JOB DONE.\n") as rd:
            jobs = [job(5, "matdyn", "DependencyNeverSatisfied"), job(6, "report", "Dependency"),
                    job(102, "q2r", "Dependency"), job(103, "matdyn", "Dependency"), job(104, "report", "Dependency")]
            s = pp.summarize(rd.path, jobs=jobs)
            self.assertEqual([j["id"] for j in s["live_jobs"]], ["6", "102", "103", "104"])
            never = [m for _, m in s["warnings"] if "will never start" in m]
            self.assertEqual(len(never), 1)
            self.assertIn("start: 5. Check squeue", never[0])
            self.assertTrue(any(lv == "warn" and "matdyn, rtsc-x-report" in m for lv, m in s["warnings"]))
        # (v) the same leftovers, but the resubmitted ph timed out: every job of either chain waits on a failed ph
        q_block.t = 0.0
        with RunDir(head(1) + q_block(1, 2, [(falling(3), 1.0, "converged"), (falling(4), 1.0, "running")])) as rd:
            jobs = [job(2, "q2r", "DependencyNeverSatisfied"), job(3, "matdyn", "Dependency"),
                    job(4, "report", "Dependency"), job(102, "q2r", "DependencyNeverSatisfied"),
                    job(103, "matdyn", "Dependency"), job(104, "report", "Dependency")]
            s = pp.summarize(rd.path, jobs=jobs)
            self.assertEqual((s["state"], s["live_jobs"]), ("not running", []))
            self.assertTrue(any("start: 2 3 4 102 103 104." in m for _, m in s["warnings"]))
        # (vi) the failed ph job is still finishing while its resubmission already waits for a node: leave it alone
        text = head() + q_block(1, 2, [(falling(4), 10.0, "failed")]) + "   JOB DONE.\n"
        with RunDir(text) as rd:
            jobs = [job(200, "ph", "None", "COMPLETING"), job(201, "ph", "Priority"), job(202, "q2r", "Dependency")]
            s = pp.summarize(rd.path, jobs=jobs)
            self.assertEqual(s["state"], "stopped")
            self.assertFalse(any("will never start" in m for _, m in s["warnings"]))
            self.assertEqual([j["id"] for j in s["live_jobs"]], ["200", "201", "202"])

    def test_a_suspended_ph_job_still_owns_its_ph_out(self):
        q_block.t = 0.0
        with RunDir(self.running_text(falling(4))) as rd:
            old = time.time() - 3 * 3600
            os.utime(rd.work / "ph.out", (old, old))
            job = {"id": "41", "name": "rtsc-x-ph", "state": "SUSPENDED", "used": "3:00:00", "left": "1:00:00",
                   "reason": "None", "workdir": str(rd.work)}
            s = pp.summarize(rd.path, jobs=[job])
            card = pp.render_card(s)
        self.assertEqual(s["state"], "suspended")
        self.assertIn('class="pill s-suspended"', card)
        self.assertIsNotNone(s["eta"])
        self.assertFalse(any("earlier attempt" in m for _, m in s["warnings"]))
        self.assertFalse(any(m.startswith("Quiet") for _, m in s["warnings"]))   # a suspended job writes nothing
        self.assertIn(".s-pending,.s-suspended{", pp.CSS)

    def test_the_watcher_leaves_its_own_job_out(self):
        rows = ["900|progress|RUNNING|1:00|3-23:00:00|c3|/w/r/run", "901|rtsc-x-ph|RUNNING|1:00|1:00:00|c1|/w/r/run"]
        old = os.environ.get("SLURM_JOB_ID")
        try:
            with FakeSqueue(rows):
                os.environ["SLURM_JOB_ID"] = "900"
                self.assertEqual([j["id"] for j in pp.squeue_jobs("u")], ["901"])
                del os.environ["SLURM_JOB_ID"]
                self.assertEqual([j["id"] for j in pp.squeue_jobs("u")], ["900", "901"])
        finally:
            os.environ.pop("SLURM_JOB_ID", None)
            if old is not None:
                os.environ["SLURM_JOB_ID"] = old

    def test_quiet_looks_at_the_ph_job_only(self):
        text = head(1) + q_block(1, 1, [(falling(3), 1.0, "converged")]) + "   JOB DONE.\n"
        with RunDir(text) as rd:
            old = time.time() - 3 * 3600
            os.utime(rd.work / "ph.out", (old, old))
            job = {"id": "5", "name": "rtsc-x-matdyn", "state": "RUNNING", "used": "45:00", "left": "5:00",
                   "reason": "c1", "workdir": str(rd.work)}
            s = pp.summarize(rd.path, jobs=[job])
        self.assertEqual(s["state"], "finished")
        self.assertFalse(any(m.startswith("Quiet") for _, m in s["warnings"]))
        self.assertEqual(s["live_jobs"], [job])

    def test_recovered_piece_keeps_ph_x_iteration_numbers(self):
        line = "      iter # {:3d} total cpu time : {:8.1f} secs   av.it.:   8.0\n" \
               "      thresh= 1.000E-02 alpha_mix =  0.300 |ddv_scf|^2 =  1.000E-09\n"
        text = (head(1) + "     Calculation of q =    0.0000000   0.0000000   0.0000000\n"
                "     There are    2 irreducible representations\n     Representation #   2 mode #   2\n"
                + "".join(line.format(n, 10.0 * n) for n in range(61, 64)))
        with RunDir(text) as rd:
            s = pp.summarize(rd.path, jobs=None)
            self.assertEqual(pp.iteration_number(s["piece"]), 63)
            self.assertTrue(any(m.startswith("Many iterations") for _, m in s["warnings"]))
            card = pp.render_card(s)
        self.assertIn("try 63", card)
        self.assertIn("piece 2: 63 iterations", card)

    def test_band_structure_step_and_missing_dirs(self):
        text = head() + q_block(1, 2, [(falling(5), 10.0, "converged")] * 2) + "     Calculation of q =    0.0000000   0.0000000   0.5790552\n"
        with RunDir(text) as rd:
            s = pp.summarize(rd.path, jobs=None)
            self.assertEqual(s["q"].index, 2)
            self.assertIsNone(s["piece"])
            self.assertIn("computing electron bands", pp.render_card(s))
        s = pp.summarize(Path("/nonexistent/run-dir"), jobs=None)
        self.assertEqual(s["state"], "not started")
        self.assertIn("Directory not found", pp.render_card(s))

    def test_recovered_run_counts_pieces_done_before(self):
        statuses = {1: "Done", 2: "Done", 3: "To be done", 4: "Not done in this run"}
        text = head() + q_block(1, 4, [(falling(6), 10.0, "running")], statuses)
        q = pp.parse_ph_out(text).current_q
        self.assertEqual((q.done_before, q.in_scope, q.converged), (2, 3, 2))


class PageAndCommandLine(unittest.TestCase):
    def test_names_are_escaped_and_nothing_is_fetched(self):
        q_block.t = 0.0
        with RunDir(head(1) + q_block(1, 1, [(falling(3), 1.0, "running")]), name='a<b>&"c') as rd:
            page = pp.render_html([pp.summarize(rd.path, jobs=None)], title="<t>")
        self.assertNotIn("<b>&", page)
        self.assertIn("a&lt;b&gt;&amp;&quot;c", page)
        self.assertIn("&lt;t&gt;", page)
        self.assertNotRegex(page, r"""(src|href)\s*=\s*["']?(https?:)?//""")
        self.assertNotIn("@import", page)
        self.assertTrue(page.rstrip().endswith("</html>"))

    def test_out_inside_the_repository_is_refused(self):
        target = ROOT / "progress-test-should-not-exist.html"
        self.assertFalse(target.exists(), f"remove {target} left by an earlier run")
        self.addCleanup(lambda: target.unlink() if target.exists() else None)
        res = subprocess.run([sys.executable, str(SCRIPT), "--out", str(target), str(FIX)],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertFalse(target.exists())
        self.assertIsNone(pp.check_out_path(ROOT / "data/raw/hazel/progress.html"))
        self.assertIsNotNone(pp.check_out_path(ROOT / "docs/progress.html"))
        self.assertIsNone(pp.check_out_path(Path(tempfile.gettempdir()) / "progress.html"))

    def test_command_line_text_and_page(self):
        with RunDir((FIX / "al_ldisp.ph.out.txt").read_text()) as rd, tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "p.html"
            env = {**os.environ, "PATH": "/nonexistent"}   # no squeue
            res = subprocess.run([sys.executable, str(SCRIPT), "--text", "--out", str(out), str(rd.path)],
                                 capture_output=True, text=True, timeout=60, env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("[FINISHED]", res.stdout)
            self.assertIn("squeue not available", res.stdout)
            self.assertTrue(out.read_text().rstrip().endswith("</html>"))
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["p.html"], "no temporary file left behind")

    def test_loop_stops_when_no_job_is_left(self):
        q_block.t = 0.0
        sleeps = []
        saved = (pp.squeue_jobs, pp.time.sleep)
        pp.squeue_jobs = lambda user=None: []
        pp.time.sleep = bounded_sleep(sleeps)
        try:
            with RunDir(head(1) + q_block(1, 1, [(falling(3), 1.0, "converged")])) as rd, \
                    tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "p.html"
                rc = pp.main(["--every", "60", "--out", str(out), str(rd.path)])
                self.assertTrue(out.exists())
        finally:
            pp.squeue_jobs, pp.time.sleep = saved
        self.assertEqual(rc, 0)
        self.assertEqual(sleeps, [60.0] * (pp.IDLE_ROUNDS_TO_STOP - 1))

    def test_parses_as_python_3_7(self):
        # Hazel's python3 comes from the run environment, whose version is not pinned here.
        ast.parse(SCRIPT.read_text(), feature_version=(3, 7))


if __name__ == "__main__":
    unittest.main()
