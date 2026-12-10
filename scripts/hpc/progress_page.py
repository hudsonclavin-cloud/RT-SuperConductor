#!/usr/bin/env python3
"""Show how far ph.x runs have got: a self-refreshing web page, or a few lines of text.

    python3 scripts/hpc/progress_page.py RUN_DIR [RUN_DIR ...]                      # text, once
    python3 scripts/hpc/progress_page.py --out ~/progress.html RUN_DIR ...          # page, once
    python3 scripts/hpc/progress_page.py --out ~/progress.html --every 60 RUN_DIR   # page, every 60 s

RUN_DIR is a directory made by submit_phonon_chain.sh (it holds run/ph.out), or a directory that holds ph.out
itself. Standard library only, so it runs on a login or compute node. The page carries no external files or
scripts; it reloads itself every 60 s, so a browser tab left open on it keeps up with a loop started with --every,
where a browser can reach the file live. On 2026-12-10 Open OnDemand's Files app on Hazel showed a test HTML file
as source text, in the one way tried (docs/hazel-runbook.md, "Live progress page"). The text view needs no browser.

It reads, for each run:
- ph.out: which q-point and which piece (irreducible representation) ph.x is on, how many pieces are done, and
  |ddv_scf|^2 after every iteration of the piece in progress. The "total cpu time" that ph.x prints beside each
  iteration tracks elapsed time since ph.x started (F33), so it is used and labelled as elapsed time;
- ph.in: start_q and last_q, if set;
- squeue (if the command exists): the Slurm jobs whose working directory is the run's, as the chain sets it.

It does not read frequencies, dynamical matrices or electron-phonon lines, so neither the page nor the text holds
a phonon or coupling result. Keep the page outside the repository anyway: --out inside it is refused, except under
data/raw/, which git ignores.

Warnings, worst first:
- stopped: ph.x printed "No convergence has been achieved" (it stops after that and still prints JOB DONE);
- diverging: in the piece in progress, the highest of the latest DIVERGE_WINDOW values of |ddv_scf|^2 is at least
  DIVERGE_RATIO times the lowest value in that piece, and that lowest value is DIVERGE_AFTER or more iterations
  old; or a value is not a finite number. Taking the highest of the latest few keeps a climb that alternates
  between high and low values from switching the warning off every other iteration. The Zr6Ga2Ni benchmark run
  that stopped on 2026-12-10 climbed this way (docs/hazel-runbook.md, "Live progress page");
- behind: at the pace of the pieces finished so far, ph.x will not finish its q-points before the job's time limit;
- quiet: the ph job is running but ph.out has not changed for QUIET_MIN_S, or for five times the latest
  iteration's length if that is longer;
- jobs that will never start: when ph has stopped without success, the jobs queued after it (afterok) stay pending
  for ever, and so do all the jobs after any other job of the chain that failed. Slurm very likely marks only the
  job right after the failed one DependencyNeverSatisfied and leaves the rest on plain Dependency (not yet seen on
  Hazel; the rule below fires as well if it marks them all). So when nothing of the run is running and every
  pending job waits on a dependency, one of them DependencyNeverSatisfied, the page names them all; otherwise, or
  when two queued jobs of the run share a name (an earlier chain's leftovers beside a resubmitted one), it names
  only the jobs marked DependencyNeverSatisfied, except after ph ran and stopped without success while no ph job
  is waiting to start other than one the page lists as never starting, when every job still queued for the run
  waits on it, whichever chain it belongs to. The --every loop does not wait for the jobs it names;
- many iterations: the piece in progress has reached iteration SLOW_ITERATIONS (the number ph.x prints, which a
  recovered run may carry on from before the restart).
The time projections assume the pieces still to come take as long as the median finished piece (at this q-point
if one has finished here, otherwise anywhere in this ph.out), and that every q-point not yet started has as many
pieces as the current one (or, while the current one is still computing its electron bands, as the largest count
seen so far in this ph.out). They are rough, and while a ph job is suspended they still count the time since
ph.out last changed as time spent on the piece in progress.
"""
from __future__ import annotations

import argparse
import getpass
import html
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

DIVERGE_RATIO = 100.0   # latest |ddv_scf|^2 over the lowest in this piece
DIVERGE_AFTER = 10      # iterations since that lowest value
DIVERGE_WINDOW = 3      # the highest of this many latest values is compared
QUIET_MIN_S = 30 * 60
SLOW_ITERATIONS = 60
REFRESH_S = 60
IDLE_ROUNDS_TO_STOP = 3

FLOAT = r"[-+]?\d+\.\d+(?:[EeDd][-+]?\d+)?"
RE_NQ = re.compile(r"^\s*\(\s*(\d+)\s+q-points\)")
RE_QLIST_ROW = re.compile(rf"^\s*(\d+)\s+({FLOAT})\s+({FLOAT})\s+({FLOAT})\s*$")
RE_CALC_Q = re.compile(rf"^\s*Calculation of q\s*=\s*({FLOAT})\s+({FLOAT})\s+({FLOAT})")
RE_THRESHOLD = re.compile(rf"^\s*convergence threshold\s*=\s*({FLOAT}|\d+\.?\d*[EeDd][-+]?\d+)")
RE_NIRR = re.compile(r"^\s*There are\s+(\d+)\s+irreducible representations?")
RE_IRR_STATUS = re.compile(r"^\s*Representation\s+(\d+)\s+\d+\s+modes?\s+-\s+(.+?)\s*$")
RE_REP = re.compile(r"^\s*Representation #\s*(\d+)\s+modes?\s+#")
RE_ITER = re.compile(r"^\s*iter #\s*(\d+|\*+)\s+total cpu time :\s*([\d.]+|\*+)\s+secs\s+av\.it\.:\s*([\d.]+|\*+)")
RE_DDV = re.compile(r"alpha_mix\s*=\s*([\d.]+)\s+\|ddv_scf\|\^2\s*=\s*(\S+)")
RE_NAMELIST_INT = r"(?im)^[^!\n]*\b{}\s*=\s*(\d+)"


def _to_float(text: str) -> float:
    """A Fortran number; a field of asterisks (overflow) or anything unreadable is infinity."""
    t = text.strip().replace("D", "E").replace("d", "e")
    m = re.fullmatch(r"([-+]?\d*\.\d+)([-+]\d{3})", t)   # Fortran drops the E for three-digit exponents
    if m:
        t = m.group(1) + "E" + m.group(2)
    try:
        return float(t)
    except ValueError:
        return math.inf


class Piece:
    def __init__(self, rep: int):
        self.rep = rep
        self.iterations: list[int] = []
        self.elapsed: list[float] = []     # ph.x's "total cpu time": elapsed seconds since ph.x started
        self.ddv: list[float] = []
        self.alpha_mix: float | None = None
        self.status = "running"            # running | converged | failed
        self.started_after: float = 0.0    # elapsed time at the end of the previous piece in this ph.out

    @property
    def end(self) -> float | None:
        return self.elapsed[-1] if self.elapsed else None

    @property
    def duration(self) -> float | None:
        return None if self.end is None else self.end - self.started_after


class QPoint:
    def __init__(self, index: int | None, coords: tuple):
        self.index = index
        self.coords = coords
        self.n_irr: int | None = None
        self.irr_status: dict[int, str] = {}
        self.pieces: list[Piece] = []
        self.bands_done = False

    @property
    def in_scope(self) -> int | None:
        """Pieces this run has to do at this q-point (those not marked 'Not done in this run')."""
        if self.irr_status:
            return sum(1 for s in self.irr_status.values() if not s.lower().startswith("not done"))
        return self.n_irr

    @property
    def done_before(self) -> int:
        """Pieces a recovered run found already done."""
        return sum(1 for s in self.irr_status.values() if s.lower() == "done")

    @property
    def converged(self) -> int:
        return self.done_before + sum(1 for p in self.pieces if p.status == "converged")


class PhOut:
    def __init__(self):
        self.qlist: list[tuple] = []
        self.nq: int | None = None
        self.qpoints: list[QPoint] = []
        self.threshold: float | None = None
        self.failed = False
        self.job_done = False

    @property
    def current_q(self) -> QPoint | None:
        return self.qpoints[-1] if self.qpoints else None

    @property
    def current_piece(self) -> Piece | None:
        q = self.current_q
        return q.pieces[-1] if q and q.pieces else None

    def finished_pieces(self) -> list[Piece]:
        return [p for q in self.qpoints for p in q.pieces if p.status == "converged" and p.duration is not None]


def parse_ph_out(text: str) -> PhOut:
    out = PhOut()
    last_end = 0.0
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = RE_NQ.match(line)
        if m and not out.qlist:
            out.nq = int(m.group(1))
            j = i + 1
            while j < len(lines) and not RE_QLIST_ROW.match(lines[j]) and j < i + 3:
                j += 1
            while j < len(lines):
                r = RE_QLIST_ROW.match(lines[j])
                if not r:
                    break
                out.qlist.append(tuple(_to_float(r.group(k)) for k in (2, 3, 4)))
                j += 1
            i = j
            continue
        m = RE_CALC_Q.match(line)
        if m:
            coords = tuple(_to_float(m.group(k)) for k in (1, 2, 3))
            index = None
            for n, q in enumerate(out.qlist, start=1):
                if all(abs(a - b) < 2e-6 for a, b in zip(coords, q)):
                    index = n
                    break
            out.qpoints.append(QPoint(index, coords))
            i += 1
            continue
        q = out.current_q
        m = RE_THRESHOLD.match(line)
        if m:
            out.threshold = _to_float(m.group(1))
        elif "End of band structure calculation" in line and q:
            q.bands_done = True
        elif q is not None and RE_NIRR.match(line):
            q.n_irr = int(RE_NIRR.match(line).group(1))
        elif q is not None and RE_IRR_STATUS.match(line):
            r = RE_IRR_STATUS.match(line)
            q.irr_status[int(r.group(1))] = r.group(2)
        elif q is not None and RE_REP.match(line):
            piece = Piece(int(RE_REP.match(line).group(1)))
            piece.started_after = last_end
            q.pieces.append(piece)
        elif RE_ITER.match(line):
            piece = out.current_piece
            if piece is not None:
                r = RE_ITER.match(line)
                piece.iterations.append(int(r.group(1)) if r.group(1).isdigit() else len(piece.iterations) + 1)
                piece.elapsed.append(_to_float(r.group(2)))
        elif "|ddv_scf|^2" in line:
            piece = out.current_piece
            r = RE_DDV.search(line)
            if piece is not None and r:
                piece.alpha_mix = _to_float(r.group(1))
                piece.ddv.append(_to_float(r.group(2)))
        elif "No convergence has been achieved" in line:
            out.failed = True
            if out.current_piece:
                out.current_piece.status = "failed"
        elif "Convergence has been achieved" in line:
            piece = out.current_piece
            if piece is not None and piece.status == "running":
                piece.status = "converged"
                if piece.end is not None:
                    last_end = piece.end
        elif "JOB DONE" in line:
            out.job_done = True
        i += 1
    return out


def divergence(ddv: list[float]) -> str | None:
    """Why the piece in progress looks like it is diverging, or None."""
    if not ddv:
        return None
    if any(not math.isfinite(v) for v in ddv):
        return "|ddv_scf|^2 is no longer a finite number"
    best = min(ddv)
    since = len(ddv) - 1 - ddv.index(best)
    recent = max(ddv[-DIVERGE_WINDOW:])
    if best > 0 and since >= DIVERGE_AFTER and recent >= DIVERGE_RATIO * best:
        return (f"|ddv_scf|^2 has reached {recent / best:,.0f} times its lowest value in this piece within the "
                f"latest {DIVERGE_WINDOW} iterations; the lowest was {since} iterations ago")
    return None


def iteration_number(piece) -> int:
    """The iteration number ph.x printed last (a recovered run may carry on its count), else the lines seen."""
    return piece.iterations[-1] if piece.iterations else len(piece.ddv)


def read_scope(run_dir: Path) -> tuple:
    """start_q and last_q from ph.in, if set."""
    try:
        text = (run_dir / "ph.in").read_text(errors="replace")
    except OSError:
        return None, None
    found = []
    for name in ("start_q", "last_q"):
        m = re.search(RE_NAMELIST_INT.format(name), text)
        found.append(int(m.group(1)) if m else None)
    return tuple(found)


def parse_slurm_time(text: str) -> float | None:
    """Seconds in a Slurm time field ([D-]HH:MM:SS, MM:SS); None for UNLIMITED and the like."""
    m = re.fullmatch(r"(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+)", text.strip())
    if not m:
        return None
    d, h, mi, s = (int(g) if g else 0 for g in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def squeue_jobs(user: str | None = None) -> list[dict] | None:
    """This user's Slurm jobs, or None when squeue is missing or fails."""
    exe = shutil.which("squeue")
    if not exe:
        return None
    user = user or os.environ.get("USER") or getpass.getuser()
    try:
        res = subprocess.run([exe, "-h", "-u", user, "-o", "%i|%j|%T|%M|%L|%R|%Z"],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    # Run as a Slurm job (--every), leave this watcher's own job out. An array or heterogeneous job, which squeue
    # prints as 123_4 or 123+0, is not recognised; the runbook's command is neither.
    me = os.environ.get("SLURM_JOB_ID")
    jobs = []
    for row in res.stdout.splitlines():
        parts = row.split("|", 6)
        if len(parts) == 7:
            job = dict(zip(("id", "name", "state", "used", "left", "reason", "workdir"), parts))
            if me and job["id"] == me:
                continue
            job["reason"] = job["reason"].strip().strip("()")   # squeue writes a pending reason as "(Priority)"
            jobs.append(job)
    return jobs


def _same_dir(a: str, b: Path) -> bool:
    try:
        return os.path.normpath(a) == os.path.normpath(str(b)) or os.path.realpath(a) == os.path.realpath(str(b))
    except OSError:
        return False


def work_dir(run_dir: Path) -> Path:
    return run_dir / "run" if (run_dir / "run").is_dir() else run_dir


def fmt_duration(seconds: float | None) -> str:
    if seconds is None or not math.isfinite(seconds):
        return "unknown"
    s = int(round(max(seconds, 0)))
    if s < 90:
        return f"{s} s"
    if s < 90 * 60:
        return f"{round(s / 60)} min"
    h, m = divmod(round(s / 60), 60)
    if h < 48:
        return f"{h} h {m:02d} min"
    d, h = divmod(h, 24)
    return f"{d} d {h} h"


def fmt_sci(v: float | None) -> str:
    if v is None:
        return "none yet"
    if not math.isfinite(v):
        return "not a number"
    return f"{v:.1e}"


def summarize(run_dir: Path, jobs: list[dict] | None, now: float | None = None) -> dict:
    """Everything the page and the text show for one run."""
    now = time.time() if now is None else now
    wd = work_dir(run_dir)
    ph_path = wd / "ph.out"
    s = {"name": run_dir.name or str(run_dir), "path": str(run_dir), "exists": run_dir.is_dir(),
         "has_ph_out": ph_path.is_file(), "jobs": [], "warnings": [], "state": "not started"}
    if jobs is not None:
        s["jobs"] = [j for j in jobs if _same_dir(j["workdir"], wd)]
    s["slurm_known"] = jobs is not None
    # A started job (running, finishing, or suspended) has written its own output; a pending one has not.
    running = [j for j in s["jobs"] if j["state"] in ("RUNNING", "COMPLETING", "SUSPENDED")]
    pending = [j for j in s["jobs"] if j["state"] in ("PENDING", "CONFIGURING", "REQUEUED", "RESIZING")]
    # When a job of the chain fails, Slurm very likely marks only the job right after it DependencyNeverSatisfied;
    # the ones after that wait on a pending job and show plain "Dependency" for ever (not yet seen on Hazel). So if
    # nothing of this run has started and every pending job waits on a dependency, one of them never satisfiable,
    # none of them will ever start. Two queued jobs with one name mean an earlier chain's leftovers sit beside a
    # resubmitted chain, whose jobs may show plain "Dependency" for a moment after one of its jobs succeeded, until
    # Slurm's next pass; then only the jobs Slurm itself marks are named.
    names = [j["name"] for j in s["jobs"]]
    two_chains = sorted({n for n in names if names.count(n) > 1})
    on_dep = [j for j in pending if j["reason"] in ("Dependency", "DependencyNeverSatisfied")]
    doomed = (not running and pending and not two_chains and len(on_dep) == len(pending)
              and any(j["reason"] == "DependencyNeverSatisfied" for j in pending))
    never = list(pending) if doomed else [j for j in pending if j["reason"] == "DependencyNeverSatisfied"]
    if two_chains:
        s["warnings"].append(("warn", "More than one queued job is named " + ", ".join(two_chains) + ": jobs of an "
                                      "earlier chain are probably still queued. Cancel them first (item 4 of “Gaps "
                                      "found” in docs/hazel-candidates.md)."))
    is_ph = lambda j: j["name"].endswith("-ph") or j["name"] == "ph"   # the chain names it rtsc-<name>-ph
    ph_job = next((j for j in running if is_ph(j)), None)
    ph_queued = next((j for j in pending if is_ph(j) and j not in never), None)

    ph = parse_ph_out(ph_path.read_text(errors="replace")) if s["has_ph_out"] else None
    s["ph"] = ph
    start_q, last_q = read_scope(wd)
    nq = ph.nq if ph and ph.nq else (len(ph.qlist) if ph and ph.qlist else None)
    s["nq"], s["start_q"], s["last_q"] = nq, start_q, last_q
    lo = start_q or 1
    hi = last_q or nq
    s["scope"] = (lo, hi) if hi else None

    if ph is None:
        s["state"] = "running" if running else ("pending" if pending else "not started")
        s["live_jobs"] = [j for j in s["jobs"] if j not in never]
        if never:
            s["warnings"].append(("bad", "These jobs wait for a job that did not succeed and will never start: "
                                         + " ".join(j["id"] for j in never) + ". Check squeue, then cancel them "
                                         "with scancel."))
        return s

    age = max(0.0, now - ph_path.stat().st_mtime)
    s["ph_age"] = age
    q, piece = ph.current_q, ph.current_piece
    s["q"], s["piece"] = q, piece
    finished = ph.finished_pieces()
    here = [p.duration for p in (q.pieces if q else []) if p.status == "converged" and p.duration is not None]
    pool = here or [p.duration for p in finished]
    med = statistics.median(pool) if pool else None
    s["median_piece"] = med
    s["median_basis"] = (f"{len(here)} finished piece{'s' if len(here) != 1 else ''} at this q-point" if here else
                         f"{len(pool)} finished piece{'s' if len(pool) != 1 else ''} in this ph.out" if pool else None)
    s["iter_len"] = (piece.elapsed[-1] - piece.elapsed[-2]) if piece and len(piece.elapsed) >= 2 else None

    # rough time left for ph.x
    eta = None
    n_here = None
    if med is not None and q is not None and not ph.failed and not ph.job_done:
        known = [x.in_scope for x in ph.qpoints if x.in_scope]
        n_here = q.in_scope or (max(known) if known else None)
    if med is not None and q is not None and not ph.failed and not ph.job_done and n_here:
        rem_here = max(0, n_here - q.converged)
        current_left = 0.0
        if piece and piece.status == "running":
            rem_here = max(0, rem_here - 1)
            spent = (piece.end or piece.started_after) + age - piece.started_after
            current_left = max(0.0, med - spent)
        later_q = 0
        if s["scope"] and q.index:
            later_q = max(0, s["scope"][1] - q.index)
        eta = current_left + med * (rem_here + later_q * n_here)
        s["later_q"] = later_q
    s["eta"] = eta

    # state and warnings. The chain starts ph as "ph.x ... > ph.out", so a ph job writes ph.out afresh when it
    # starts: while one is running, ph.out is its own; while one only waits, ph.out is from an earlier attempt.
    stale = False
    if ph_job:
        s["state"] = ("stopped" if ph.failed else "finished" if ph.job_done
                      else "suspended" if ph_job["state"] == "SUSPENDED" else "running")
    elif ph_queued:
        stale = True
        s["state"] = "running" if running else "pending"
        s["warnings"].append(("ok", "The ph.out here is from an earlier attempt; the queued ph job will write a "
                                    "new one when it starts."))
    elif ph.failed:
        s["state"] = "stopped"
    elif ph.job_done:
        s["state"] = "finished"
    elif jobs is None:
        s["state"] = "unknown"
    else:
        s["state"] = "not running"
        s["warnings"].append(("bad", "No ph job in the queue for this run, and ph.out has no JOB DONE: it was "
                                     "stopped (time limit, cancel or crash). sacct says which."))
    if s["state"] == "stopped":
        s["warnings"].insert(0, ("bad", "Stopped: ph.x printed “No convergence has been achieved” and gave up."))
    if stale:
        s["eta"] = None
    if s["state"] in ("stopped", "not running") and not ph_queued:
        # no other ph job waits to start, so these wait (afterok) on a ph that did not succeed, of either chain. While a
        # failed ph job is still finishing beside a resubmitted one, the resubmitted chain is left alone.
        never = pending
    if never:
        s["warnings"].append(("bad", "These jobs wait for a job that did not succeed and will never start: "
                                     + " ".join(j["id"] for j in never) + ". Check squeue, then cancel them "
                                     "with scancel."))
    s["live_jobs"] = [j for j in s["jobs"] if j not in never]
    if (piece is not None and piece.status == "running" and not stale
            and s["state"] in ("running", "suspended", "unknown", "not running")):
        why = divergence(piece.ddv)
        if why:
            s["warnings"].insert(0, ("bad", "Diverging: " + why + ". The Zr6Ga2Ni benchmark run that stopped on "
                                            "2026-12-10 climbed like this; consider stopping the job."))
        elif iteration_number(piece) >= SLOW_ITERATIONS:
            s["warnings"].append(("warn", f"Many iterations: this piece is at iteration {iteration_number(piece)}."))
    if ph_job and eta is not None:
        left = parse_slurm_time(ph_job["left"])
        if left is not None and eta > left:
            s["warnings"].append(("warn", f"Behind: at this pace ph.x needs about {fmt_duration(eta)} more, and the "
                                          f"job has {fmt_duration(left)} left."))
    if ph_job and ph_job["state"] == "RUNNING":   # a suspended job writes nothing
        quiet = max(QUIET_MIN_S, 5 * s["iter_len"]) if s["iter_len"] else QUIET_MIN_S
        if age > quiet:
            s["warnings"].append(("warn", f"Quiet: ph.out has not changed for {fmt_duration(age)}."))
    return s


# ---------------------------------------------------------------- text

def render_text(summaries: list[dict], now: float | None = None) -> str:
    now = time.time() if now is None else now
    out = [f"Phonon runs at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now))}"]
    for s in summaries:
        out.append("")
        out.append(f"{s['name']}  [{s['state'].upper()}]  {s['path']}")
        for j in s["jobs"]:
            extra = f"{j['used']} used, {j['left']} left" if j["state"] == "RUNNING" else j["reason"]
            out.append(f"  job {j['id']} {j['name']}: {j['state']} ({extra})")
        if not s["slurm_known"]:
            out.append("  Slurm: squeue not available here")
        ph = s.get("ph")
        if ph is None:
            out.append("  no ph.out yet" if s["exists"] else "  directory not found")
            continue
        q, piece = s["q"], s["piece"]
        if q is not None:
            where = f"q-point {q.index or '?'} of {s['nq'] or '?'}"
            if s["scope"] and s["scope"] != (1, s["nq"]):
                where += f" (this run: {s['scope'][0]} to {s['scope'][1]})"
            out.append(f"  {where}; pieces done {q.converged} of {q.in_scope or '?'}")
            if piece is not None:
                best = min(piece.ddv) if piece.ddv else None
                out.append(f"  piece {piece.rep}: iteration {iteration_number(piece)}, |ddv_scf|^2 "
                           f"{fmt_sci(piece.ddv[-1] if piece.ddv else None)} (lowest {fmt_sci(best)}, "
                           f"target {fmt_sci(ph.threshold)}) [{piece.status}]")
            elif not q.bands_done and q.index != 1:
                out.append("  computing electron bands for this q-point")
        out.append(f"  ph.out last written {fmt_duration(s['ph_age'])} ago"
                   + (f"; rough time left {fmt_duration(s['eta'])}" if s.get("eta") is not None else ""))
        for level, msg in s["warnings"]:
            out.append(f"  {'!!' if level == 'bad' else '! '} {msg}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- html

CSS = """
:root{--bg:#070b18;--panel:#0f1630;--panel2:#141d3d;--ink:#e8edff;--muted:#8d98c8;--line:#26305a;
--accent:#5cc8ff;--accent2:#a78bfa;--ok:#3ddc97;--warn:#ffc857;--bad:#ff5d73}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
min-height:100vh;overflow-x:hidden}
body:before{content:"";position:fixed;inset:-50%;z-index:-1;opacity:.35;
background-image:radial-gradient(circle,#2a3770 1.2px,transparent 1.6px);background-size:28px 28px;
animation:drift 40s linear infinite;transform:rotate(8deg)}
@keyframes drift{to{background-position:280px 140px}}
header{padding:22px 16px 6px;max-width:1200px;margin:auto}
h1{margin:0;font-size:22px;letter-spacing:.3px}
.sub{color:var(--muted);font-size:13px}
.wave{display:flex;gap:10px;height:34px;align-items:center;margin:10px 0 4px}
.wave i{width:12px;height:12px;border-radius:50%;background:radial-gradient(circle at 35% 35%,#fff,var(--accent) 45%,#1b5f8a);
box-shadow:0 0 12px var(--accent);animation:jig 1.8s ease-in-out infinite;animation-delay:calc(var(--k) * -.18s)}
@keyframes jig{0%,100%{transform:translateY(-9px)}50%{transform:translateY(9px)}}
main{max-width:1200px;margin:auto;padding:8px 16px 40px;display:grid;gap:18px;align-items:start;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr))}
.card{background:linear-gradient(160deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:16px;padding:16px 18px;
box-shadow:0 10px 30px #0008;animation:rise .6s ease-out both;position:relative;overflow:hidden}
.card.bad{border-color:var(--bad);animation:rise .6s ease-out both,alarm 1.6s ease-in-out infinite}
@keyframes alarm{50%{box-shadow:0 0 0 2px var(--bad),0 0 28px #ff5d7366}}
@keyframes rise{from{opacity:0;transform:translateY(12px)}}
.top{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.name{font-weight:650;font-size:17px;word-break:break-all}
.path{color:var(--muted);font-size:12px;word-break:break-all}
.pill{display:inline-flex;align-items:center;gap:7px;padding:3px 11px;border-radius:99px;font-size:12px;font-weight:700;letter-spacing:.6px}
.pill:before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.s-running{color:var(--ok);background:#3ddc9718}.s-running:before{animation:pulse 1.2s ease-out infinite}
.s-pending,.s-suspended{color:var(--accent);background:#5cc8ff18}.s-pending:before{animation:blink 2s steps(2) infinite}
.s-finished{color:var(--ok);background:#3ddc9718}
.s-stopped,.s-notrunning{color:var(--bad);background:#ff5d7318}
.s-notstarted,.s-unknown{color:var(--muted);background:#8d98c818}
@keyframes pulse{0%{box-shadow:0 0 0 0 currentColor}100%{box-shadow:0 0 0 9px transparent}}
@keyframes blink{50%{opacity:.2}}
.jobs{margin:8px 0 0;font-size:13px;color:var(--muted)}
.jobs b{color:var(--ink);font-weight:600}
.warn{margin:12px 0 0;padding:9px 12px;border-radius:10px;font-size:14px}
.warn.lvl-bad{background:#ff5d7333;border:1px solid #ff5d7377;border-left:4px solid var(--bad)}
.warn.lvl-warn{background:#ffc85726;border:1px solid #ffc85766;border-left:4px solid var(--warn)}
.warn.lvl-ok{background:#3ddc971a;border:1px solid #3ddc9744;border-left:4px solid var(--ok)}
.row{display:flex;gap:18px;align-items:center;margin-top:14px;flex-wrap:wrap}
.ring{flex:none;width:118px;height:118px}
.ring circle{fill:none;stroke-width:10}
.ring .bg{stroke:#1f2a52}
.ring .fg{stroke:url(#g);stroke-linecap:round;transform:rotate(-90deg);transform-origin:50% 50%;
animation:grow 1.4s cubic-bezier(.2,.8,.2,1) both}
@keyframes grow{from{stroke-dashoffset:289.03}}
.ring text{fill:var(--ink);font-weight:700;font-size:20px;text-anchor:middle}
.ring .small{fill:var(--muted);font-size:10px;font-weight:500}
.stats{flex:1;min-width:220px;display:grid;grid-template-columns:auto 1fr;gap:3px 12px;font-size:13.5px}
.stats dt{color:var(--muted)}.stats dd{margin:0;font-variant-numeric:tabular-nums}
.qtrack{display:flex;gap:5px;margin-top:14px}
.qtrack span{flex:1;height:12px;border-radius:4px;border:1px solid var(--line);position:relative;overflow:hidden}
.qtrack .done{background:linear-gradient(90deg,var(--accent),var(--accent2));border-color:transparent}
.qtrack .now{border-color:var(--accent);background:repeating-linear-gradient(-45deg,#5cc8ff55 0 6px,#5cc8ff22 6px 12px);
background-size:17px 17px;animation:stripes .8s linear infinite}
.qtrack .fail{background:var(--bad);border-color:transparent}
.qtrack .out{opacity:.25;background:repeating-linear-gradient(45deg,#8d98c833 0 2px,transparent 2px 6px)}
@keyframes stripes{to{background-position:17px 0}}
.qlabel{display:flex;justify-content:space-between;color:var(--muted);font-size:12px;margin-top:4px}
.chart{margin-top:14px;background:#0a1024;border:1px solid var(--line);border-radius:12px;padding:8px 10px 4px}
.chart h3{margin:0 0 2px;font-size:12px;color:var(--muted);font-weight:600;letter-spacing:.4px}
.chart svg{width:100%;height:auto;display:block}
.trace{fill:none;stroke:url(#g2);stroke-width:2.2;stroke-linejoin:round;stroke-dasharray:1;stroke-dashoffset:1;
animation:draw 1.8s ease-out .2s forwards}
@keyframes draw{to{stroke-dashoffset:0}}
.target{stroke:var(--ok);stroke-dasharray:5 5;stroke-width:1.2;opacity:.8}
.axis{fill:var(--muted);font-size:9px}
.head{fill:#fff;animation:beat 1.2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}
.head.bad{fill:var(--bad)}
@keyframes beat{50%{transform:scale(1.8);opacity:.6}}
.bars rect{fill:var(--accent2);opacity:.75;transform-box:fill-box;transform-origin:bottom;animation:up .9s ease-out both}
.bars rect.cur{fill:var(--accent);opacity:1;animation:up .9s ease-out both,glow 1.4s ease-in-out infinite}
@keyframes up{from{transform:scaleY(0)}}
@keyframes glow{50%{opacity:.45}}
details{margin:6px auto 0;max-width:1200px;padding:0 16px;color:var(--muted);font-size:13.5px}
details summary{cursor:pointer;color:var(--ink)}
.age.stale{color:var(--bad);font-weight:700}
footer{max-width:1200px;margin:auto;padding:0 16px 30px;color:var(--muted);font-size:12px}
@media (prefers-reduced-motion:reduce){*,*:before{animation:none!important}.trace{stroke-dashoffset:0}}
"""

GLOSSARY = """
<details><summary>What am I looking at?</summary>
<ul>
<li>ph.x works out how the atoms in the crystal jiggle. It splits the job into <b>q-points</b> (wave patterns
running through the crystal: the bar of boxes) and each q-point into <b>pieces</b> (one family of jiggles each:
the ring).</li>
<li>For each piece it guesses, checks and corrects, over and over. The line shows how far off it still is after
each try, on a log scale: lower is better. The piece is done when the line drops below the green dashed target.</li>
<li>A line that turns round and keeps climbing means the corrections are making things worse. The page then turns
red. One of the Zr6Ga2Ni benchmark runs did this before it stopped on 2026-12-10.</li>
<li>The small bars count how many tries each finished piece needed. Times are rough projections from the pieces
already finished.</li>
</ul></details>
"""


DEFS = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>'
        '<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#5cc8ff"/>'
        '<stop offset="1" stop-color="#a78bfa"/></linearGradient>'
        '<linearGradient id="g2" x1="0" x2="1"><stop offset="0" stop-color="#a78bfa"/>'
        '<stop offset="1" stop-color="#5cc8ff"/></linearGradient></defs></svg>')


def _esc(x) -> str:
    return html.escape(str(x), quote=True)


def _ring(done: int, total: int | None) -> str:
    c = 289.03
    frac = (done / total) if total else 0.0
    off = c * (1 - min(max(frac, 0.0), 1.0))
    label = f"{done}/{total}" if total else f"{done}/?"
    return (f'<svg class="ring" viewBox="0 0 118 118" role="img" aria-label="pieces done {_esc(label)}">'
            '<circle class="bg" cx="59" cy="59" r="46"/>'
            f'<circle class="fg" cx="59" cy="59" r="46" stroke-dasharray="{c}" style="stroke-dashoffset:{off:.2f}"/>'
            f'<text x="59" y="62">{_esc(label)}</text><text class="small" x="59" y="78">pieces done</text></svg>')


def _trace(piece, threshold: float | None, alarm: bool) -> str:
    vals = [v for v in piece.ddv if v > 0 and math.isfinite(v)]
    if not vals:
        return '<div class="chart"><h3>No iterations in this piece yet</h3></div>'
    logs = [math.log10(v) for v in vals]
    t = math.log10(threshold) if threshold and threshold > 0 else None
    lo = min(logs + ([t] if t is not None else [])) - 0.5
    hi = max(logs) + 0.5
    w, h, padl, padr, padt, padb = 320.0, 120.0, 30.0, 8.0, 8.0, 16.0
    n = len(logs)

    def xy(k, v):
        x = padl + (w - padl - padr) * (k / (n - 1) if n > 1 else 1.0)
        y = padt + (h - padt - padb) * (hi - v) / (hi - lo)
        return x, y

    pts = [xy(k, v) for k, v in enumerate(logs)]
    d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    parts = [f'<svg viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-label="error after each iteration">']
    decades = list(range(math.ceil(lo), math.floor(hi) + 1))
    step = max(1, math.ceil(len(decades) / 6))          # at most about six labels, so they never overlap
    for e in decades:
        _, y = xy(0, e)
        parts.append(f'<line x1="{padl}" x2="{w - padr}" y1="{y:.1f}" y2="{y:.1f}" stroke="#1b2448"/>')
        if e % step == 0:
            parts.append(f'<text class="axis" x="2" y="{y + 3:.1f}">1e{e}</text>')
    if t is not None:
        _, y = xy(0, t)
        parts.append(f'<line class="target" x1="{padl}" x2="{w - padr}" y1="{y:.1f}" y2="{y:.1f}"/>')
    if n > 1:
        parts.append(f'<path class="trace" pathLength="1" d="{d}"/>')
    x, y = pts[-1]
    parts.append(f'<circle class="head{" bad" if alarm else ""}" cx="{x:.1f}" cy="{y:.1f}" r="3.2"/>')
    parts.append(f'<text class="axis" x="{padl}" y="{h - 3}">iteration 1</text>'
                 f'<text class="axis" x="{w - padr}" y="{h - 3}" text-anchor="end">{n}</text></svg>')
    return ('<div class="chart"><h3>ERROR LEFT AFTER EACH TRY, THIS PIECE (|ddv_scf|&#178;, log scale; dashed = '
            'target)</h3>' + "".join(parts) + "</div>")


def _bars(q) -> str:
    counts = [(iteration_number(p), p.status == "running", p.rep) for p in q.pieces]
    if not counts:
        return ""
    top = max(c for c, _, _ in counts) or 1
    w, h, gap = 320.0, 46.0, 3.0
    bw = min(18.0, (w - gap * (len(counts) - 1)) / len(counts))
    rects = []
    for k, (c, cur, rep) in enumerate(counts):
        bh = max(2.0, (h - 4) * c / top)
        rects.append(f'<rect class="{"cur" if cur else ""}" x="{k * (bw + gap):.1f}" y="{h - bh:.1f}" width="{bw:.1f}" '
                     f'height="{bh:.1f}" rx="2" style="animation-delay:{k * 0.04:.2f}s"><title>piece {rep}: '
                     f'{c} iterations</title></rect>')
    return ('<div class="chart"><h3>TRIES NEEDED BY EACH PIECE AT THIS Q-POINT</h3>'
            f'<svg class="bars" viewBox="0 0 {w:.0f} {h:.0f}">' + "".join(rects) + "</svg></div>")


def _qtrack(s) -> str:
    nq, q = s.get("nq"), s.get("q")
    if not nq:
        return ""
    lo, hi = s["scope"] if s.get("scope") else (1, nq)
    cur = q.index if q else None
    cells = []
    for k in range(1, nq + 1):
        if k < lo or k > hi:
            cls = "out"
        elif cur is not None and k < cur:
            cls = "done"
        elif cur is not None and k == cur:
            cls = {"finished": "done", "stopped": "fail"}.get(s["state"], "now")
        else:
            cls = ""
        cells.append(f'<span class="{cls}" title="q-point {k}"></span>')
    scope = f"this run does q-points {lo} to {hi}" if (lo, hi) != (1, nq) else f"{nq} q-points"
    return (f'<div class="qtrack">{"".join(cells)}</div><div class="qlabel"><span>q-point '
            f'{_esc(cur or "?")} of {nq}</span><span>{_esc(scope)}</span></div>')


def render_card(s: dict) -> str:
    state_cls = "s-" + s["state"].replace(" ", "")
    bad = any(level == "bad" for level, _ in s["warnings"])
    out = [f'<section class="card{" bad" if bad else ""}"><div class="top"><div><div class="name">{_esc(s["name"])}'
           f'</div><div class="path">{_esc(s["path"])}</div></div>'
           f'<span class="pill {state_cls}">{_esc(s["state"].upper())}</span></div>']
    if s["jobs"]:
        js = []
        for j in s["jobs"]:
            extra = (f'{_esc(j["used"])} used, {_esc(j["left"])} left' if j["state"] == "RUNNING"
                     else _esc(j["reason"]))
            js.append(f'<b>{_esc(j["name"])}</b> {_esc(j["id"])}: {_esc(j["state"].lower())} ({extra})')
        out.append('<div class="jobs">' + " &#183; ".join(js) + "</div>")
    elif not s["slurm_known"]:
        out.append('<div class="jobs">Slurm state not available here (no squeue)</div>')
    for level, msg in s["warnings"]:
        out.append(f'<div class="warn lvl-{level}">{_esc(msg)}</div>')
    ph = s.get("ph")
    if ph is None:
        out.append(f'<div class="warn lvl-ok">{"No ph.out yet." if s["exists"] else "Directory not found."}</div></section>')
        return "".join(out)
    if not s["warnings"] and s["state"] == "running":
        out.append('<div class="warn lvl-ok">No warning: the error in the piece in progress has not climbed back up.</div>')
    q, piece = s["q"], s["piece"]
    out.append(_qtrack(s))
    stats = []
    if piece is not None:
        best = min(piece.ddv) if piece.ddv else None
        label = "Piece in progress" if piece.status == "running" else "Last piece"
        stats += [(label, f"#{piece.rep}, try {iteration_number(piece)} ({piece.status})"),
                  ("Error now", fmt_sci(piece.ddv[-1] if piece.ddv else None)),
                  ("Lowest this piece", fmt_sci(best)),
                  ("Target", fmt_sci(ph.threshold))]
        if piece.alpha_mix is not None:
            stats.append(("Mixing (alpha_mix)", f"{piece.alpha_mix:g}"))
    elif q is not None and not q.bands_done:
        stats.append(("Now", "computing electron bands for this q-point"))
    if s.get("iter_len") is not None:
        stats.append(("Last try took", fmt_duration(s["iter_len"])))
    if s.get("median_piece") is not None:
        stats.append(("Typical piece", f'{fmt_duration(s["median_piece"])} ({_esc(s["median_basis"])})'))
    if s.get("eta") is not None:
        stats.append(("Rough time left", fmt_duration(s["eta"])))
    stats.append(("ph.out written", f'{fmt_duration(s["ph_age"])} ago'))
    ring = _ring(q.converged, q.in_scope) if q is not None else ""
    out.append('<div class="row">' + ring + '<dl class="stats">'
               + "".join(f"<dt>{_esc(k)}</dt><dd>{_esc(v)}</dd>" for k, v in stats) + "</dl></div>")
    if piece is not None:
        out.append(_trace(piece, ph.threshold, bad))
    if q is not None:
        out.append(_bars(q))
    out.append("</section>")
    return "".join(out)


def render_html(summaries: list[dict], now: float | None = None, title: str = "Phonon runs") -> str:
    now = time.time() if now is None else now
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
    atoms = "".join(f'<i style="--k:{k}"></i>' for k in range(14))
    cards = "".join(render_card(s) for s in summaries)
    js = ("(function(){var g=%d;function t(){var a=Math.round(Date.now()/1000-g),e=document.getElementById('age');"
          "if(!e)return;e.textContent=a<90?a+' s ago':Math.round(a/60)+' min ago';if(a>300)e.className='age stale';}"
          "t();setInterval(t,1000);setTimeout(function(){location.reload()},%d);})();" % (int(now), (REFRESH_S + 5) * 1000))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<meta http-equiv=\"refresh\" content=\"{REFRESH_S}\"><title>{_esc(title)}</title>"
            f"<style>{CSS}</style></head><body>{DEFS}<header><h1>{_esc(title)}</h1>"
            f"<div class=\"wave\" aria-hidden=\"true\">{atoms}</div>"
            f"<div class=\"sub\">Written {stamp} (<span id=\"age\" class=\"age\">reloads every {REFRESH_S} s</span>)"
            "</div></header>"
            f"{GLOSSARY}<main>{cards}</main>"
            "<footer>Made by scripts/hpc/progress_page.py from ph.out and squeue. It reads no frequencies or "
            "coupling values.</footer>"
            f"<script>{js}</script></body></html>\n")


# ---------------------------------------------------------------- main

def check_out_path(out: Path) -> str | None:
    """Why --out may not be used, or None. Inside the repository only data/raw/ (ignored by git) is allowed."""
    target = out.expanduser().resolve()
    try:
        rel = target.relative_to(REPO_ROOT)
    except ValueError:
        return None
    if rel.parts[:2] == ("data", "raw"):
        return None
    return f"refusing --out {out}: it is inside the repository ({REPO_ROOT}); write it outside, e.g. ~/progress.html"


def write_atomic(path: Path, text: str) -> None:
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".progress-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run_dirs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, help="write the page here (atomically)")
    ap.add_argument("--text", action="store_true", help="print the text view (the default without --out)")
    ap.add_argument("--every", type=float, help="repeat every this many seconds (needs --out)")
    ap.add_argument("--max-hours", type=float, default=100.0, help="stop a --every loop after this long")
    ap.add_argument("--title", default="Phonon runs")
    a = ap.parse_args(argv)
    if a.every is not None and a.out is None:
        ap.error("--every needs --out")
    if a.every is not None and a.every < 10:
        ap.error("--every must be at least 10 seconds")
    if a.out is not None:
        why = check_out_path(a.out)
        if why:
            print(why, file=sys.stderr)
            return 2
    started = time.time()
    idle = 0
    while True:
        jobs = squeue_jobs()
        now = time.time()
        summaries = [summarize(d.expanduser(), jobs, now) for d in a.run_dirs]
        if a.out is not None:
            write_atomic(a.out, render_html(summaries, now, a.title))
        if a.text or a.out is None:
            sys.stdout.write(render_text(summaries, now))
            sys.stdout.flush()
        if a.every is None:
            return 0
        if jobs is not None:
            idle = 0 if any(s.get("live_jobs") for s in summaries) else idle + 1
            if idle >= IDLE_ROUNDS_TO_STOP:
                print(f"no job for these runs in {IDLE_ROUNDS_TO_STOP} checks in a row; stopping", file=sys.stderr)
                return 0
        if now - started > a.max_hours * 3600:
            print("--max-hours reached; stopping", file=sys.stderr)
            return 0
        time.sleep(a.every)


if __name__ == "__main__":
    sys.exit(main())
