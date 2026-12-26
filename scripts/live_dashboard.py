#!/usr/bin/env python3
"""A live view of a local GPU training run, in a browser on the same machine.

    python scripts/live_dashboard.py runs/overnight-20261122          # then open http://localhost:8765
    python scripts/live_dashboard.py runs/eph-20261128 --port 9000 --open

Run it in a second terminal beside the training. It only reads the run's output folder and asks ``nvidia-smi``
about the GPU. It never writes there and never starts, stops or touches the training.

What it shows, refreshed every 2 seconds:
- whether the run is alive: a wheel that turns while new numbers keep arriving and stops when they do not;
- the GPU: utilisation, memory, temperature, power, and the last 20 minutes of the first two;
- the network being trained now: validation loss after each epoch (``live.jsonl``, written by the trainers
  through ``scripts/live_metrics.py``), beside the last few networks;
- every network finished so far, and every job of an overnight run (``driver.log``) with its time and loss.
  For a folder with no ``live.jsonl``, such as a finished run, these come from the logs it already holds
  (``train.log``, ``log.txt``), so the page can replay an old run too.

It shows validation losses, times and GPU numbers only. It does not show log text, predictions or candidates.

Safety: it listens on 127.0.0.1 only, so no other machine can reach it; it serves two fixed addresses and no files;
it refuses requests whose Host header is not localhost (a web page on the internet cannot talk to it). The page
loads nothing from the internet.

Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
DEFAULT_PORT = 8765
POLL_S = 2                   # how often the page asks for new numbers
# A file the trainers write once, last: when it is newer than every other sign of activity, the run is over.
# run.json: local_gpu_train.py and structure_gpu_train.py (train and pretrain), in their own --out folder.
# share/result.json: eph_gpu.py train (result.json at the top level of a share/ folder copied out of such a run).
# The overnight driver's job folders hold run.json too, but one level down, where this list does not look.
FINISHED_MARKERS = ("run.json", "result.json", "share/result.json")
# overnight_gpu.py rewrites share/summary.json after EVERY job, with "exit_code": null, and writes the exit code
# only at the very end; a copied share/ folder has it at the top level. So these count only with a non-null code.
SUMMARY_MARKERS = ("summary.json", "share/summary.json")
MAX_SUMMARY_BYTES = 2_000_000
GPU_EVERY_S = 3.0            # how often nvidia-smi is asked
GPU_KEEP = 400               # samples kept: about 20 minutes
SCAN_DEPTH = 3               # folders below the run folder that are searched
MAX_FILES = 300              # files read per kind, a guard against a huge folder
MAX_LOG_BYTES = 8_000_000    # a larger log is not read
MAX_MEMBERS = 3000           # networks kept for the "finished" chart
RUNNING_S, QUIET_S = 120, 900    # no new line for this long: "quiet", then "idle"
SKIP_DIRS = {"members", "tmp", "__pycache__", ".git", "node_modules"}

TS = r"(?P<ts>\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)"
NUM = r"[-+0-9.eE]+"
RE_START = re.compile(rf"^{TS} \[start\] (?P<name>\S+) \(attempt (?P<attempt>\d+); about (?P<est>[\d.]+) min"
                      rf"(?:; (?P<left>[\d.]+) h left)?")
RE_DONE = re.compile(rf"^{TS} \[done\] (?P<name>[^:\s]+): (?P<minutes>[\d.]+) min, mean validation BCE "
                     rf"(?P<bce>{NUM}|None)")
RE_FAILED = re.compile(rf"^{TS} \[FAILED\] (?P<name>\S+)")
RE_SKIP = re.compile(rf"^{TS} \[skip\] (?P<name>[^:\s]+)")
RE_MEMBER_BCE = re.compile(rf"^(?:\d\d:\d\d:\d\d )?\s*fold (?P<fold>\d+) seed (?P<seed>\d+): best epoch (?P<be>\d+) of "
                           rf"(?P<ne>\d+), validation BCE (?P<val>{NUM}), (?P<sec>[\d.]+) s")
RE_MEMBER_MSE = re.compile(rf"^{TS} member (?P<i>\d+) \((?P<phase>\w+)\) .*: validation MSE (?P<val>{NUM}), "
                           rf"Tc column {NUM}, (?P<min>[\d.]+) min")


def number(text):
    """A finite float, or None."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def whole(value):
    """A whole number from 0 to a billion, or None. Text, booleans, NaN and infinity are not numbers here."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float) and math.isfinite(value) and value == int(value):
        value = int(value)
    return value if isinstance(value, int) and 0 <= value <= 10**9 else None


def local_time(text: str):
    try:
        return time.mktime(time.strptime(text, "%Y-%m-%d %H:%M:%S"))
    except (ValueError, OverflowError):
        return None


def clean(obj):
    """Make ``obj`` safe for strict JSON: a float that is not finite becomes None."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


# -- the logs a run already writes -----------------------------------------------------------------------------

def parse_driver_log(text: str) -> dict:
    """Jobs of an overnight run, in the order they first appear: name, state, minutes, mean validation BCE.

    Only the lines that start, finish, fail or skip a job are read. Everything else, including the line that
    names the output folder and the text printed after a failure, is ignored.
    """
    jobs: dict[str, dict] = {}
    hours_left = None
    for line in text.splitlines():
        if m := RE_START.match(line):
            job = jobs.setdefault(m["name"], {"name": m["name"]})
            job.update(state="running", started=local_time(m["ts"]), est_min=number(m["est"]),
                       attempt=int(m["attempt"]), minutes=None, bce=None)
            hours_left = number(m["left"])
        elif m := RE_DONE.match(line):
            job = jobs.setdefault(m["name"], {"name": m["name"]})
            job.update(state="done", minutes=number(m["minutes"]), bce=number(m["bce"]), ended=local_time(m["ts"]))
        elif m := RE_FAILED.match(line):
            jobs.setdefault(m["name"], {"name": m["name"]}).update(state="failed")
        elif m := RE_SKIP.match(line):
            jobs.setdefault(m["name"], {"name": m["name"]}).setdefault("state", "skipped")
    return {"jobs": list(jobs.values()), "hours_left": hours_left}


def parse_member_log(text: str) -> tuple[list[dict], str | None]:
    """Finished networks named in a ``train.log`` or an ``eph`` ``log.txt``, and which loss they report."""
    members, metric = [], None
    for line in text.splitlines():
        if m := RE_MEMBER_BCE.match(line):
            members.append({"label": f"fold {m['fold']} seed {m['seed']}", "val": number(m["val"]),
                            "best_epoch": int(m["be"]), "seconds": number(m["sec"])})
            metric = "validation BCE"
        elif m := RE_MEMBER_MSE.match(line):
            members.append({"label": f"member {m['i']} ({m['phase']})", "val": number(m["val"]),
                            "best_epoch": None, "seconds": (number(m["min"]) or 0.0) * 60.0})
            metric = "validation MSE"
    return members, metric


class Cached:
    """Parse a file again only when its size or time has changed."""

    def __init__(self, parse):
        self.parse, self.seen = parse, {}

    def get(self, path: Path):
        try:
            stat = path.stat()
        except OSError:
            self.seen.pop(path, None)
            return None
        key = (stat.st_mtime_ns, stat.st_size)
        hit = self.seen.get(path)
        if hit is None or hit[0] != key:
            if stat.st_size > MAX_LOG_BYTES:
                return None
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                return None
            hit = (key, self.parse(text))
            self.seen[path] = hit
        return hit[1]


# -- the live stream the trainers write ------------------------------------------------------------------------

class LiveFile:
    """One ``live.jsonl``, read a little at a time. A half-written last line waits for its end."""

    def __init__(self, path: Path):
        self.path, self.offset, self.rest = path, 0, b""
        self.members: dict[str, dict] = {}
        self.last_t = None
        self.cap = math.inf                         # no line's time may pass the file's own last write by over 2 s

    def poll(self) -> None:
        try:
            info = self.path.stat()
            size, self.cap = info.st_size, info.st_mtime + 2.0      # 2 s: some file systems keep coarse times
        except OSError:
            return
        if size < self.offset:                      # the file was replaced by a shorter one: start again
            self.offset, self.rest, self.members, self.last_t = 0, b"", {}, None
        if size == self.offset:
            return
        try:
            with open(self.path, "rb") as handle:
                handle.seek(self.offset)
                data = handle.read(min(size - self.offset, 16_000_000))
        except OSError:
            return
        self.offset += len(data)
        *lines, self.rest = (self.rest + data).split(b"\n")
        for raw in lines:
            try:
                self.apply(json.loads(raw.decode("utf-8", errors="replace")))
            except Exception:                       # noqa: BLE001  any damaged or hostile line is skipped on its own
                continue                            # (a bad line must never cost the good lines after it)

    def member(self, label: str, t: float) -> dict:
        found = self.members.get(label)
        if found is None:
            found = self.members[label] = {"label": label, "t0": t, "epochs": [], "done": False, "best_epoch": None,
                                           "best_val": None, "seconds": None, "max_epochs": None, "metric": None,
                                           "t_last": t}
            if len(self.members) > 600:
                self.members.pop(next(iter(self.members)))
        return found

    def apply(self, record: dict) -> None:
        event, label, t = record["event"], str(record["label"])[:200], number(record["t"])
        if t is None:
            raise ValueError("no usable time")
        t = min(t, self.cap)                        # a time in the future would keep the run "running" until then
        self.last_t = t if self.last_t is None else max(self.last_t, t)
        if event == "begin":
            self.members.pop(label, None)           # the same label again is a new attempt
            m = self.member(label, t)
            m["max_epochs"] = whole(record.get("max_epochs"))      # numbers only: the page writes it into HTML
            metric = record.get("metric")
            m["metric"] = metric[:60] if isinstance(metric, str) else None
        elif event == "epoch":
            epoch, val = whole(record["epoch"]), number(record.get("val"))
            if epoch is None:
                raise ValueError("no usable epoch number")
            m = self.member(label, t)
            if m["epochs"] and epoch <= m["epochs"][-1][0]:
                m["epochs"] = []
            m["epochs"].append([epoch, val, t])
            del m["epochs"][:-1500]
            m["t_last"], m["done"] = t, False
            if val is not None and (m["best_val"] is None or val < m["best_val"]):
                m["best_val"], m["best_epoch"] = val, epoch
        elif event == "end":
            m = self.member(label, t)
            m["done"], m["t_last"] = True, t
            m["seconds"] = number(record.get("seconds"))
            if whole(record.get("best_epoch")) is not None:
                m["best_epoch"] = whole(record["best_epoch"])
            if number(record.get("best_val")) is not None:
                m["best_val"] = number(record["best_val"])


# -- the GPU ---------------------------------------------------------------------------------------------------

class GpuPoller(threading.Thread):
    """Ask ``nvidia-smi`` every few seconds and keep the last ones. A missing or failing ``nvidia-smi`` is shown
    as "not available", never as an error."""

    QUERY = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw"

    def __init__(self, every: float = GPU_EVERY_S, keep: int = GPU_KEEP):
        super().__init__(daemon=True)
        self.every, self.history, self.last, self.lock = every, deque(maxlen=keep), None, threading.Lock()
        self.stop_flag = threading.Event()

    @staticmethod
    def parse(line: str):
        parts = [p.strip() for p in line.rsplit(",", 5)]
        if len(parts) < 6:
            return None
        n = [number(p) for p in parts[1:6]]          # "[N/A]" and "Not Supported" become None
        return {"name": parts[0], "util": n[0], "mem_used": n[1], "mem_total": n[2], "temp": n[3], "power": n[4]}

    def sample(self) -> None:
        exe = shutil.which("nvidia-smi")
        reading = None
        if exe:
            try:
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                out = subprocess.run([exe, f"--query-gpu={self.QUERY}", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=8, creationflags=flags)
                lines = [l for l in out.stdout.splitlines() if l.strip()]
                if out.returncode == 0 and lines:
                    reading = self.parse(lines[0])
                    if reading:
                        reading["count"] = len(lines)
            except (OSError, subprocess.SubprocessError, ValueError):
                reading = None
        with self.lock:
            self.last = reading
            if reading:
                self.history.append([round(time.time(), 1), reading["util"], reading["mem_used"]])

    def run(self) -> None:
        while not self.stop_flag.is_set():
            self.sample()
            self.stop_flag.wait(self.every)

    def snapshot(self) -> dict:
        with self.lock:
            if self.last is None:
                return {"available": False}
            return {"available": True, **self.last, "history": list(self.history)}


# -- one run folder --------------------------------------------------------------------------------------------

class RunView:
    def __init__(self, run_dir: Path, gpu: GpuPoller | None = None):
        self.run_dir, self.gpu = Path(run_dir), gpu
        self.live: dict[Path, LiveFile] = {}
        self.driver = Cached(parse_driver_log)
        self.logs = Cached(parse_member_log)
        self.lock = threading.Lock()

    def walk(self):
        """Files of interest under the run folder, ``SCAN_DEPTH`` folders deep, without symbolic links."""
        found = {"live": [], "driver": [], "logs": []}
        base = str(self.run_dir)
        if not os.path.isdir(base):
            return found
        for root, dirs, files in os.walk(base, followlinks=False):
            depth = 0 if root == base else len(Path(root).relative_to(base).parts)
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS] if depth < SCAN_DEPTH else []
            for name in files:
                path = Path(root, name)
                if path.is_symlink():
                    continue
                if name == "live.jsonl":
                    found["live"].append(path)
                elif name == "driver.log":
                    found["driver"].append(path)
                elif name in ("train.log", "log.txt"):
                    found["logs"].append(path)
        for key in found:
            found[key] = sorted(found[key])[:MAX_FILES]
        return found

    def stream_name(self, path: Path) -> str:
        rel = path.parent.relative_to(self.run_dir)
        return str(rel).replace("\\", "/") if rel.parts else "."

    def state(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        with self.lock:
            return self._state(now)

    def _marker_time(self, rel: str):
        path = self.run_dir / rel
        try:
            if path.is_symlink():
                return None
            return path.stat().st_mtime
        except OSError:
            return None

    def finished_at(self):
        """When the run's last file landed (see FINISHED_MARKERS and SUMMARY_MARKERS), or None while it is not there."""
        found = [t for t in (self._marker_time(rel) for rel in FINISHED_MARKERS) if t is not None]
        for rel in SUMMARY_MARKERS:
            stamp = self._marker_time(rel)
            if stamp is None:
                continue
            try:
                path = self.run_dir / rel
                if path.stat().st_size > MAX_SUMMARY_BYTES:
                    continue
                code = json.loads(path.read_text(encoding="utf-8", errors="replace")).get("exit_code")
            except (OSError, ValueError, AttributeError):
                continue
            if code is not None:                     # null while the driver still runs jobs; a number at the end
                found.append(stamp)
        return max(found) if found else None

    def _state(self, now: float) -> dict:
        files = self.walk()
        jobs, hours_left = [], None
        for path in files["driver"][:1]:
            parsed = self.driver.get(path)
            if parsed:
                jobs, hours_left = parsed["jobs"], parsed["hours_left"]
        order = {job["name"]: i for i, job in enumerate(jobs)}

        # live events, per folder
        for path in files["live"]:
            if path not in self.live:
                self.live[path] = LiveFile(path)
            self.live[path].poll()
        for gone in [p for p in self.live if p not in files["live"]]:
            del self.live[gone]

        streams = {}                                    # folder name -> list of member dicts
        live_folders = set()
        for path, lf in self.live.items():
            if lf.members:
                name = self.stream_name(path)
                live_folders.add(name)
                streams[name] = list(lf.members.values())

        metric, from_log = None, {}
        for path in files["logs"]:
            name = re.sub(r"^share(?:/|$)", "", self.stream_name(path)) or "."   # share/ holds copies of the logs
            if name in live_folders:
                continue
            parsed = self.logs.get(path)
            if parsed and parsed[0]:
                for m in parsed[0]:                  # a later line for the same network replaces an earlier one
                    from_log.setdefault(name, {})[m["label"]] = m
                metric = parsed[1] or metric

        # the current network: the one with the newest line (a network that crashed without an end line is not it)
        current, current_stream = None, None
        for name, members in streams.items():
            for m in members:
                # a tie goes to the later network in the same live.jsonl (begin re-adds its label at the end);
                # between folders it is not a rule: a file goes to the end of self.live when this view finds it, and
                # again when it comes back after missing a poll, so an open view and a fresh one can differ
                if current is None or m["t_last"] >= current["t_last"]:
                    current, current_stream = m, name
        for name, members in streams.items():
            for m in members:
                if m["metric"]:
                    metric = m["metric"]

        finished = []
        for name in sorted(set(streams) | set(from_log), key=lambda n: (order.get(n, len(order)), n)):
            if name in streams:
                done = sorted((m for m in streams[name] if m["done"] and m["best_val"] is not None),
                              key=lambda m: m["t_last"])
                finished += [{"s": name, "l": m["label"], "v": m["best_val"], "be": m["best_epoch"],
                              "sec": m["seconds"]} for m in done]
            else:
                finished += [{"s": name, "l": m["label"], "v": m["val"], "be": m["best_epoch"], "sec": m["seconds"]}
                             for m in from_log[name].values() if m["val"] is not None]
        finished = finished[-MAX_MEMBERS:]

        cur = None
        if current is not None:
            ep = current["epochs"]
            cur = {"stream": current_stream, "label": current["label"], "done": current["done"],
                   "epoch": ep[-1][0] if ep else None, "max_epochs": current["max_epochs"],
                   "best_epoch": current["best_epoch"], "best_val": current["best_val"],
                   "epochs": [[e, v] for e, v, _ in ep],
                   "last_epoch_s": round(max(0.0, ep[-1][2] - ep[-2][2]), 2) if len(ep) > 1 else None,
                   "elapsed_s": round(max(0.0, (now if not current["done"] else current["t_last"]) - current["t0"]), 1)}
        recent = []
        if current is not None:
            others = [(m["t_last"], name, m) for name, ms in streams.items() for m in ms if m is not current
                      and m["epochs"]]
            for _, name, m in sorted(others, key=lambda x: x[0])[-5:]:
                recent.append({"stream": name, "label": m["label"], "best_epoch": m["best_epoch"],
                               "epochs": [[e, v] for e, v, _ in m["epochs"]]})

        # alive or not: the newest of any live line, any log write, any job line
        stamps = [lf.last_t for lf in self.live.values() if lf.last_t]
        for kind in ("driver", "logs", "live"):
            for path in files[kind]:
                try:
                    stamps.append(path.stat().st_mtime)
                except OSError:
                    pass
        activity = max(stamps) if stamps else None
        finished_marker = self.finished_at()
        if activity is None and finished_marker is not None:     # e.g. a plain run made with RTSC_LIVE=0: run.json only
            activity = finished_marker
        age = None if activity is None else max(0.0, now - activity)
        gpu = self.gpu.snapshot() if self.gpu else {"available": False}
        recent_util = [p[1] for p in gpu.get("history", [])[-5:] if p[1] is not None]
        gpu_busy = bool(recent_util) and sum(recent_util) / len(recent_util) >= 30
        if activity is None:
            status = "waiting"
        elif finished_marker is not None and finished_marker >= activity - 5:
            status = "finished"
        elif age <= RUNNING_S:
            status = "running"
        elif age <= QUIET_S:
            status = "busy" if gpu_busy else "quiet"
        else:
            status = "idle"

        for job in jobs:                                 # a job that never ended, in a run that did, is not "running"
            if status in ("finished", "idle") and job.get("state") == "running":
                job["state"] = "unfinished"
        return clean({"now": now, "run": self.run_dir.name or str(self.run_dir), "status": status,
                      "age_s": None if age is None else round(age, 1), "metric": metric or "validation loss",
                      "current": cur, "recent": recent, "finished": finished, "jobs": jobs,
                      "hours_left": hours_left, "gpu": gpu})


# -- the page --------------------------------------------------------------------------------------------------

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Training live</title>
<style>
:root{--bg:#0b1020;--panel:#131b33;--line:#26325a;--ink:#e8ecff;--dim:#9aa6d6;--cur:#7dd3fc;--old:#5b6aa8;--good:#34d399;
--warn:#fbbf24;--bad:#fb7185;--a:#a78bfa}
@media (prefers-color-scheme:light){:root{--bg:#f4f6fc;--panel:#fff;--line:#d5dbef;--ink:#16203f;--dim:#5a6691;--cur:#0284c7;
--old:#a5b0d8;--good:#059669;--warn:#b45309;--bad:#dc2626;--a:#7c3aed}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:16px}
header{display:flex;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:12px}
h1{font-size:22px;margin:0}.sub{color:var(--dim);font-size:13px}
.wheel{width:34px;height:34px;border-radius:50%;border:4px solid var(--line);border-top-color:var(--good);
animation:spin 1s linear infinite;flex:none}
.wheel.busy{border-top-color:var(--warn);animation-duration:1.6s}
.wheel.quiet{border-top-color:var(--warn);animation-duration:3.5s}
.wheel.idle,.wheel.waiting,.wheel.finished{animation:none;border-top-color:var(--dim)}
.wheel.finished{border-color:var(--good)}
@keyframes spin{to{transform:rotate(360deg)}}
.badge{padding:3px 10px;border-radius:999px;font-size:13px;font-weight:600;border:1px solid var(--line)}
.badge.running{color:var(--good)}.badge.quiet,.badge.busy{color:var(--warn)}.badge.idle,.badge.waiting{color:var(--dim)}
.badge.finished{color:var(--good)}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px;min-width:0}
.card h2{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--dim);margin:0 0 8px;font-weight:600}
.wide{grid-column:1/-1}
.kv{display:grid;grid-template-columns:auto 1fr;gap:2px 14px;margin:4px 0 8px}.kv b{font-weight:600}.kv span{color:var(--dim)}
svg{width:100%;height:auto;display:block}.ax{fill:var(--dim);font-size:11px}.gl{stroke:var(--line);stroke-width:1}
.cur{stroke:var(--cur);stroke-width:2.4;fill:none}.old{stroke:var(--old);stroke-width:1.2;fill:none;opacity:.7}
.best{stroke:var(--good);stroke-width:1;stroke-dasharray:4 4}
.job{display:grid;grid-template-columns:150px 1fr 64px;gap:8px;align-items:center;font-size:13px;margin:3px 0}
.job .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar{height:10px;border-radius:5px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;background:var(--a)}
.bar i.running{background:var(--cur);animation:pulse 1.4s ease-in-out infinite}.bar i.failed{background:var(--bad)}
@keyframes pulse{50%{opacity:.45}}
.jobs{max-height:360px;overflow:auto}.note{color:var(--dim);font-size:13px;margin:6px 0 0}
.err{color:var(--bad);font-weight:600;margin:8px 0}details{margin:0 0 12px;color:var(--dim);font-size:13px}
summary{cursor:pointer;color:var(--ink)}
</style></head><body><main>
<header><div id="wheel" class="wheel waiting"></div>
<div><h1 id="title">Training live</h1><div class="sub" id="sub">connecting…</div></div>
<span id="badge" class="badge waiting">waiting</span></header>
<div id="err" class="err" hidden></div>
<details><summary>What am I looking at?</summary>
<p>The wheel turns while new numbers keep arriving from the training and stops when they stop. The curve is the
validation loss of the network being trained, after each epoch: it should fall and then flatten. Lower is better.
Dots below are every network finished so far. The GPU numbers come from the graphics card itself, so they move
even when the training has not written anything for a while. Nothing here is a prediction about any material.</p></details>
<div class="grid">
<div class="card wide"><h2>Network being trained</h2><div id="cur"></div></div>
<div class="card"><h2>GPU</h2><div id="gpu"></div></div>
<div class="card"><h2>Networks finished</h2><div id="fin"></div></div>
<div class="card wide" id="jobscard" hidden><h2>Jobs</h2><div id="jobs" class="jobs"></div></div>
</div></main>
<script>
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(x,d=4)=>x==null?'–':Number(x).toPrecision(d);
function dur(s){if(s==null)return '–';s=Math.round(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60);
 return h?`${h} h ${String(m).padStart(2,'0')} min`:m?`${m} min ${String(s%60).padStart(2,'0')} s`:`${s} s`}
function chart(series,o){const W=640,H=o.h||210,L=52,R=10,T=8,B=24;let xs=[],ys=[];
 for(const s of series)for(const p of s.pts){if(p[1]!=null){xs.push(p[0]);ys.push(p[1])}}
 if(!xs.length)return '<p class="note">No points yet.</p>';
 let x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
 if(o.ymax!=null)y1=Math.min(y1,o.ymax);if(x1===x0)x1=x0+1;if(y1===y0){y1=y0+1e-6;}
 const pad=(y1-y0)*.08;y0-=pad;y1+=pad;const X=x=>L+(x-x0)/(x1-x0)*(W-L-R),Y=y=>T+(1-(y-y0)/(y1-y0))*(H-T-B);
 let g='';for(let i=0;i<=4;i++){const v=y0+(y1-y0)*i/4,y=Y(v);g+=`<line class="gl" x1="${L}" x2="${W-R}" y1="${y}" y2="${y}"/><text class="ax" x="${L-6}" y="${y+4}" text-anchor="end">${num(v,3)}</text>`}
 g+=`<text class="ax" x="${L}" y="${H-6}">${o.xl||''} ${x0}</text><text class="ax" x="${W-R}" y="${H-6}" text-anchor="end">${x1}</text>`;
 if(o.line!=null&&o.line>=y0&&o.line<=y1)g+=`<line class="best" x1="${L}" x2="${W-R}" y1="${Y(o.line)}" y2="${Y(o.line)}"/>`;
 for(const s of series){if(s.dots){for(const p of s.pts)if(p[1]!=null&&p[1]<=y1)g+=`<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="${s.r||2.6}" fill="${p[2]||'var(--cur)'}"><title>${esc(p[3]||'')}</title></circle>`}
  else{const d=s.pts.filter(p=>p[1]!=null).map((p,i)=>(i?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('');g+=`<path class="${s.cls}" d="${d}"/>`}}
 return `<svg viewBox="0 0 ${W} ${H}" role="img">${g}</svg>`}
const PAL=['#7dd3fc','#a78bfa','#34d399','#fbbf24','#fb7185','#f472b6','#38bdf8','#c084fc'];
function render(s){
 $('title').textContent=s.run;const w=$('wheel');w.className='wheel '+s.status;
 const b=$('badge');b.className='badge '+s.status;
 const msg={running:'running',busy:'GPU busy, no new numbers',quiet:'quiet',idle:'idle',waiting:'waiting for output',finished:'finished'}[s.status]||s.status;b.textContent=msg;
 let sub=s.age_s==null?'No output found in this folder yet.':(s.status==='finished'?'The run wrote its final summary.':`Last new number ${dur(s.age_s)} ago.`);
 if(s.status==='busy')sub+=' The GPU is working, so this is probably one long epoch or the step between networks.';
 if(s.status==='quiet')sub+=' The GPU is not busy either: check the GPU card.';
 if(s.status==='idle')sub+=' Nothing has been written for a long time: is the training still running?';
 if(s.hours_left!=null)sub+=` Time budget left when the last job started: ${num(s.hours_left,3)} h.`;
 $('sub').textContent=sub+' Updated '+new Date(s.now*1000).toLocaleTimeString();
 const c=s.current;
 if(!c){const over=s.status==='finished'||s.status==='idle';
  $('cur').innerHTML='<p class="note">'+(over?'This folder holds no per-epoch numbers: the run was made before they were recorded, or with RTSC_LIVE=0. ':'No per-epoch numbers yet. The trainers write them once a network starts (live.jsonl). ')+'Finished networks and jobs below come from the logs.</p>'}
 else{const ser=s.recent.map(r=>({cls:'old',pts:r.epochs})).concat([{cls:'cur',pts:c.epochs}]);
  const kv=`<div class="kv"><span>Which</span><b>${c.stream==='.'?'':esc(c.stream)+' · '}${esc(c.label)}${c.done?' (finished)':''}</b>
  <span>Epoch</span><b>${c.epoch==null?'–':esc(c.epoch)}${c.max_epochs?' of at most '+esc(c.max_epochs):''}</b>
  <span>Lowest so far</span><b>${num(c.best_val)}${c.best_epoch?' at epoch '+esc(c.best_epoch):''}</b>
  <span>Last epoch took</span><b>${c.last_epoch_s==null?'–':num(c.last_epoch_s,3)+' s'}</b>
  <span>On this network for</span><b>${dur(c.elapsed_s)}</b></div>`;
  $('cur').innerHTML=kv+chart(ser,{xl:'epoch',line:c.best_val})+`<p class="note">Bright line: this network, ${esc(s.metric)} after each epoch. Faint lines: the last few networks. Dashed: lowest so far.</p>`}
 const g=s.gpu;
 if(!g.available)$('gpu').innerHTML='<p class="note">nvidia-smi is not available here, so there are no GPU numbers. The training itself is not affected.</p>';
 else{const h=g.history||[];
  $('gpu').innerHTML=`<div class="kv"><span>Card</span><b>${esc(g.name)}${g.count>1?' (+'+(g.count-1)+' more)':''}</b>
  <span>Busy</span><b>${g.util==null?'–':g.util+' %'}</b><span>Memory</span><b>${g.mem_used==null?'–':Math.round(g.mem_used)+' of '+Math.round(g.mem_total)+' MiB'}</b>
  <span>Temperature</span><b>${g.temp==null?'–':g.temp+' °C'}</b><span>Power</span><b>${g.power==null?'–':num(g.power,3)+' W'}</b></div>`+
  chart([{cls:'cur',pts:h.map((p,i)=>[i-h.length+1,p[1]])}],{h:120,xl:'samples ago',ymax:100})+'<p class="note">Percent busy, last ~20 minutes.</p>'}
 const f=s.finished,jobsIdx={};let k=0;
 if(!f.length)$('fin').innerHTML='<p class="note">None yet.</p>';
 else{const pts=f.map((r,i)=>{if(!(r.s in jobsIdx))jobsIdx[r.s]=k++;return [i+1,r.v,PAL[jobsIdx[r.s]%PAL.length],`${r.s} · ${r.l}: ${num(r.v)}${r.be?' (best epoch '+r.be+')':''}`]});
  const best=Math.min(...f.map(r=>r.v));
  $('fin').innerHTML=`<div class="kv"><span>Count</span><b>${f.length}</b><span>Lowest</span><b>${num(best)}</b></div>`+chart([{dots:true,pts}],{xl:'network no.',line:best,h:170})+`<p class="note">One dot per finished network, in the order finished; colour = job. Hover for details.</p>`}
 const J=s.jobs;$('jobscard').hidden=!J.length;
 if(J.length){const mx=Math.max(...J.map(j=>Math.max(j.minutes||0,j.est_min||0)),1);
  $('jobs').innerHTML=J.map(j=>{const m=j.state==='running'?Math.max((s.now-(j.started||s.now))/60,0):(j.minutes||0);
   const w=Math.min(100,m/mx*100);const t=j.state==='done'?num(j.bce,4):j.state==='running'?'running':j.state;
   return `<div class="job"><div class="nm" title="${esc(j.name)}">${esc(j.name)}</div><div class="bar"><i class="${j.state==='failed'?'failed':j.state==='running'?'running':''}" style="width:${w}%"></i></div><div style="text-align:right">${esc(t)}</div></div>`}).join('')+
   '<p class="note">Bar = minutes taken. Number = mean validation loss over the job\'s folds.</p>'}
}
let lost=0;
async function tick(){try{const r=await fetch('/api/state',{cache:'no-store'});
 if(r.status===500){let n='';try{n=(await r.json()).error||''}catch(e){}lost=0;$('err').hidden=false;
  $('err').textContent='The dashboard hit an error while reading the run folder'+(n?' ('+n+')':'')+'. Training is not affected.';return}
 if(!r.ok)throw new Error(r.status);render(await r.json());lost=0;$('err').hidden=true}
 catch(e){lost++;if(lost>=2){$('err').hidden=false;$('err').textContent='Lost contact with the dashboard program. Is it still running in its terminal?';$('wheel').className='wheel idle'}}}
tick();setInterval(tick,__POLL__);
</script></body></html>
"""

CSP_RULES = ("default-src 'none'; script-src {script}; style-src 'unsafe-inline'; connect-src 'self'; "
             "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def csp_for(page: str) -> str:
    """The policy for this page: its one script is allowed by its SHA-256 and nothing else may run, so a string
    that got into the HTML by mistake (an attribute such as onerror, a second script) is not executed."""
    script = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
    digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
    return CSP_RULES.format(script=f"'sha256-{digest}'")


class QuietServer(ThreadingHTTPServer):
    allow_reuse_address = False      # on Windows this would let a second dashboard share the port


def make_handler(view: RunView, port_ref: list):
    page_text = PAGE.replace("__POLL__", str(POLL_S * 1000))
    page, csp = page_text.encode("utf-8"), csp_for(page_text)

    class Handler(BaseHTTPRequestHandler):
        server_version = "rtsc-live"
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):                # no line per request in the terminal
            pass

        def host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            if not host:
                return True                          # an HTTP/1.0 client such as curl: not a browser
            name, _, port = host.rpartition(":") if host.count(":") == 1 else (host, "", "")
            return name in ("localhost", "127.0.0.1") and (port in ("", str(port_ref[0])))

        def send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", csp)
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            if not self.host_ok():
                return self.send(403, b"forbidden host\n", "text/plain; charset=utf-8")
            path = self.path.split("?", 1)[0]
            if path == "/":
                return self.send(200, page, "text/html; charset=utf-8")
            if path == "/api/state":
                try:
                    body = json.dumps(view.state(), allow_nan=False).encode("utf-8")
                except Exception as exc:             # a bad file must not take the page down
                    body = json.dumps({"error": type(exc).__name__}).encode("utf-8")
                    return self.send(500, body, "application/json")
                return self.send(200, body, "application/json")
            return self.send(404, b"not found\n", "text/plain; charset=utf-8")

        do_HEAD = do_GET

    return Handler


def make_server(run_dir: Path, port: int = DEFAULT_PORT, gpu: GpuPoller | None = None, tries: int = 20):
    """A server on 127.0.0.1, on ``port`` or the next free one. Port 0 asks the system for any free port."""
    view = RunView(run_dir, gpu)
    port_ref = [port]
    handler = make_handler(view, port_ref)
    last = None
    if not 0 <= port <= 65535:
        raise SystemExit(f"--port must be from 0 to 65535, not {port}")
    for offset in range(tries if port else 1):
        if port + offset > 65535:
            break
        try:
            server = QuietServer((HOST, port + offset if port else 0), handler)
        except (OSError, OverflowError) as exc:     # in use, not allowed, or past 65535
            last = exc
            continue
        port_ref[0] = server.server_address[1]
        server.daemon_threads = True
        return server, view
    raise SystemExit(f"could not open a port from {port} to {min(port + tries - 1, 65535)}: {last}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Live view of a local GPU training run, on http://localhost.")
    parser.add_argument("run_dir", type=Path, help="the training run's output folder (it may not exist yet)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"default {DEFAULT_PORT}; the next free one is used")
    parser.add_argument("--open", action="store_true", help="open the page in the default browser")
    args = parser.parse_args(argv)
    gpu = GpuPoller()
    gpu.start()
    server, view = make_server(args.run_dir, args.port, gpu)
    url = f"http://localhost:{server.server_address[1]}"
    print(f"Dashboard for {view.run_dir.name or view.run_dir}: {url}", flush=True)
    print("It only reads that folder and asks nvidia-smi about the GPU. Press Ctrl+C here to stop it; the training "
          "is not affected.", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped", flush=True)
    finally:
        gpu.stop_flag.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
