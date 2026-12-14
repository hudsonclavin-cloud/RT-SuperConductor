"""scripts/live_dashboard.py and scripts/live_metrics.py: what they read, what they show, what they refuse.

Real inputs are the two committed GPU runs under data/benchmarks/local-gpu/ (their logs hold validation losses
and times only). Everything else is built here from the line formats those logs and the trainers use.
No test needs a GPU, PyTorch or the internet. The server tests open a port on 127.0.0.1 only.
"""
import http.client
import importlib.util
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import live_dashboard as D  # noqa: E402
import live_metrics as M  # noqa: E402

OVERNIGHT = ROOT / "data/benchmarks/local-gpu/overnight-20261122"
EPH = ROOT / "data/benchmarks/local-gpu/eph-20261128"


def write_live(path: Path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        for r in records:
            handle.write(json.dumps(r) + "\n")


def run_of(label, t0, vals, done=True, metric="validation BCE", max_epochs=40):
    """live.jsonl records of one network: begin, one epoch per value, and (optionally) end."""
    out = [{"t": t0, "event": "begin", "label": label, "max_epochs": max_epochs, "metric": metric}]
    for i, v in enumerate(vals, 1):
        out.append({"t": t0 + 4 * i, "event": "epoch", "label": label, "epoch": i, "val": v, "best": min(vals[:i])})
    if done:
        out.append({"t": t0 + 4 * len(vals) + 1, "event": "end", "label": label, "best_epoch": vals.index(min(vals)) + 1,
                    "best_val": min(vals), "seconds": 4 * len(vals)})
    return out


class FakeGpu:
    def __init__(self, util=None, history=None):
        self.util = util

    def snapshot(self):
        if self.util is None:
            return {"available": False}
        return {"available": True, "name": "Test GPU", "util": self.util, "mem_used": 1000.0, "mem_total": 8000.0,
                "temp": 60.0, "power": 80.0, "count": 1, "history": [[time.time(), self.util, 1000.0]] * 6}


class ParseLogs(unittest.TestCase):
    def test_the_real_overnight_driver_log(self):
        parsed = D.parse_driver_log((OVERNIGHT / "driver.log").read_text(encoding="utf-8"))
        jobs = {j["name"]: j for j in parsed["jobs"]}
        self.assertEqual(len(parsed["jobs"]), 26)
        self.assertEqual({j["state"] for j in parsed["jobs"]}, {"done"})
        self.assertEqual(parsed["jobs"][0]["name"], "check")
        self.assertEqual(jobs["tab-default-s20"]["minutes"], 18.35)
        self.assertEqual(jobs["tab-default-s20"]["bce"], 0.44296)
        self.assertIsNone(jobs["pretrain"]["bce"])                 # "mean validation BCE None"
        self.assertEqual(jobs["tab-default-s20"]["est_min"], 12.0)

    def test_failures_skips_and_restarts(self):
        text = "\n".join([
            "2026-11-23 01:00:00 === overnight run, profile full, 8.0 h, device cuda, out C:\\Users\\someone\\runs\\x",
            "2026-11-23 01:00:01 [start] a (attempt 1; about 3 min; 8.00 h left)",
            "2026-11-23 01:03:00 [FAILED] a (exit 1). Last lines of C:\\Users\\someone\\runs\\x\\a\\train.log:",
            "  Tc prediction for the candidate is 77 K",
            "2026-11-23 01:03:01 [skip] b: would not leave time",
            "2026-11-23 01:03:02 [start] a (attempt 2; about 3 min; 7.90 h left)",
            "2026-11-23 01:05:02 [done] a: 2.0 min, mean validation BCE 0.5"])
        parsed = D.parse_driver_log(text)
        states = {j["name"]: j["state"] for j in parsed["jobs"]}
        self.assertEqual(states, {"a": "done", "b": "skipped"})
        self.assertEqual(parsed["hours_left"], 7.9)
        self.assertNotIn("someone", json.dumps(parsed))
        self.assertNotIn("77 K", json.dumps(parsed))

    def test_member_lines_of_a_train_log_and_of_the_eph_log(self):
        members, metric = D.parse_member_log("05:26:10   fold 0 seed 0: best epoch 11 of 36, validation BCE 0.49613, 125.8 s\n"
                                             "07:06:46 wrote C:\\Users\\x\\y: mean validation BCE 0.46, 102.7 min\n")
        self.assertEqual(metric, "validation BCE")
        self.assertEqual(members, [{"label": "fold 0 seed 0", "val": 0.49613, "best_epoch": 11, "seconds": 125.8}])
        members, metric = D.parse_member_log((EPH / "log.txt").read_text(encoding="utf-8"))
        self.assertEqual(metric, "validation MSE")
        self.assertEqual(len(members), 41)
        self.assertEqual(members[0]["label"], "member 0 (explore)")
        self.assertAlmostEqual(members[0]["seconds"], 10.44 * 60, places=6)

    def test_clean_removes_values_json_cannot_hold(self):
        self.assertEqual(D.clean({"a": float("nan"), "b": [1.0, float("inf")]}), {"a": None, "b": [1.0, None]})
        self.assertIsNone(D.number("nan"))
        self.assertIsNone(D.number("None"))


class LiveFileReading(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.path = self.tmp / "live.jsonl"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_epochs_best_and_end(self):
        write_live(self.path, run_of("fold 0 seed 1", 100.0, [0.9, 0.7, 0.6, 0.65]))
        lf = D.LiveFile(self.path)
        lf.poll()
        m = lf.members["fold 0 seed 1"]
        self.assertEqual([e for e, _, _ in m["epochs"]], [1, 2, 3, 4])
        self.assertEqual((m["best_val"], m["best_epoch"], m["done"], m["metric"]), (0.6, 3, True, "validation BCE"))

    def test_a_half_written_line_waits_for_its_end_and_a_damaged_line_is_skipped(self):
        records = run_of("m", 100.0, [0.9, 0.8], done=False)
        with open(self.path, "w", encoding="utf-8") as h:
            h.write(json.dumps(records[0]) + "\n")
            h.write("this is not json\n")
            h.write(json.dumps(records[1]) + "\n")
            h.write(json.dumps(records[2])[:25])             # the writer is in the middle of this line
        lf = D.LiveFile(self.path)
        lf.poll()
        self.assertEqual(len(lf.members["m"]["epochs"]), 1)
        with open(self.path, "a", encoding="utf-8") as h:
            h.write(json.dumps(records[2])[25:] + "\n")
        lf.poll()
        self.assertEqual(len(lf.members["m"]["epochs"]), 2)

    def test_a_shorter_file_means_a_new_run_and_the_same_label_again_is_a_new_attempt(self):
        write_live(self.path, run_of("m", 100.0, [0.9, 0.8, 0.7, 0.6]))
        lf = D.LiveFile(self.path)
        lf.poll()
        self.path.write_text(json.dumps(run_of("n", 500.0, [0.5], done=False)[0]) + "\n", encoding="utf-8")
        lf.poll()
        self.assertEqual(list(lf.members), ["n"])
        write_live(self.path, run_of("n", 600.0, [0.4, 0.3]))
        lf.poll()
        self.assertEqual([e for e, _, _ in lf.members["n"]["epochs"]], [1, 2])   # begin again: the old epochs are gone

    def test_a_hostile_line_costs_nothing_but_itself(self):
        """json.loads accepts Infinity and NaN; none of this may stop the good lines after it or reach the page as text."""
        lines = [
            json.dumps({"t": 1.0, "event": "begin", "label": "m", "max_epochs": "<img src=x onerror=alert(1)>",
                        "metric": "validation BCE"}),
            '{"t": 2.0, "event": "epoch", "label": "m", "epoch": Infinity, "val": 0.5}',
            '{"t": 3.0, "event": "epoch", "label": "m", "epoch": NaN, "val": 0.5}',
            '{"t": 4.0, "event": "epoch", "label": "m", "epoch": "2", "val": 0.5}',
            '{"t": 5.0, "event": "epoch", "label": "m", "epoch": 1e400, "val": 0.5}',
            '{"t": 5.5, "event": "epoch", "label": "m", "epoch": -3, "val": 0.5}',
            '{"t": 5.6, "event": "epoch", "label": "m", "epoch": true, "val": 0.5}',
            '{"t": Infinity, "event": "epoch", "label": "m", "epoch": 1, "val": 0.5}',
            '[1, 2, 3]', '"text"', '7', 'null', '{"event": "epoch"}',
            '{"t": 6.0, "event": "epoch", "label": "m", "epoch": 1, "val": 0.9}',
            '{"t": 7.0, "event": "epoch", "label": "m", "epoch": 2.0, "val": 0.8}',
            '{"t": 8.0, "event": "end", "label": "m", "best_epoch": "<b>", "best_val": 0.8}']
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        lf = D.LiveFile(self.path)
        lf.poll()
        m = lf.members["m"]
        self.assertEqual([e for e, _, _ in m["epochs"]], [1, 2])
        self.assertTrue(m["done"])
        self.assertIsNone(m["max_epochs"])                     # text where a number belongs is dropped
        self.assertEqual(m["best_epoch"], 2)                    # the "<b>" best epoch did not overwrite the real one
        self.assertEqual(lf.last_t, 8.0)                        # and an infinite time did not become "the newest"

    def test_numbers_that_reach_the_page_are_numbers(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            write_live(tmp / "live.jsonl", [{"t": 1.0, "event": "begin", "label": "m", "max_epochs": "<script>x</script>"},
                                            {"t": 2.0, "event": "epoch", "label": "m", "epoch": 1, "val": 0.5}])
            cur = D.RunView(tmp, FakeGpu()).state(3.0)["current"]
            for key in ("epoch", "max_epochs", "best_epoch"):
                self.assertTrue(cur[key] is None or type(cur[key]) is int, (key, cur[key]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_null_and_missing_values(self):
        write_live(self.path, [{"t": 1.0, "event": "begin", "label": "m"},
                               {"t": 2.0, "event": "epoch", "label": "m", "epoch": 1, "val": None},
                               {"t": 3.0, "event": "epoch", "label": "m", "epoch": 2, "val": 0.5}])
        lf = D.LiveFile(self.path)
        lf.poll()
        m = lf.members["m"]
        self.assertEqual((m["best_val"], m["best_epoch"]), (0.5, 2))


class ReportingHelper(unittest.TestCase):
    """scripts/live_metrics.py, the half that the trainers call."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.saved = os.environ.pop("RTSC_LIVE", None)
        M._path = M._label = M._began = None

    def tearDown(self):
        os.environ.pop("RTSC_LIVE", None)
        if self.saved is not None:
            os.environ["RTSC_LIVE"] = self.saved
        M._path = M._label = M._began = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def lines(self, path):
        return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines()]

    def test_writes_one_strict_json_line_per_call(self):
        M.start(self.tmp / "out")
        M.begin("fold 0 seed 1", 40, "validation BCE")
        M.epoch(1, 0.9, 0.9)
        M.epoch(2, float("nan"), float("inf"))        # JSON has no NaN: it must come out as null
        M.end(1, 0.9)
        text = (self.tmp / "out/live.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)
        got = self.lines(self.tmp / "out/live.jsonl")
        self.assertEqual([g["event"] for g in got], ["begin", "epoch", "epoch", "end"])
        self.assertEqual((got[2]["val"], got[2]["best"]), (None, None))
        self.assertEqual((got[3]["best_epoch"], got[3]["best_val"]), (1, 0.9))
        self.assertEqual(set(got[1]), {"t", "event", "label", "epoch", "val", "best"})   # nothing else is ever written

    def test_off_switch_and_other_file(self):
        os.environ["RTSC_LIVE"] = "0"
        M.start(self.tmp / "off")
        M.begin("x")
        M.epoch(1, 0.5)
        self.assertFalse((self.tmp / "off").exists())
        os.environ["RTSC_LIVE"] = str(self.tmp / "elsewhere.jsonl")
        M.start(self.tmp / "ignored")
        M.begin("x")
        self.assertTrue((self.tmp / "elsewhere.jsonl").is_file())
        self.assertFalse((self.tmp / "ignored").exists())

    def test_nothing_it_does_can_raise(self):
        (self.tmp / "afile").write_text("x", encoding="utf-8")
        M.start(self.tmp / "afile" / "below a file")     # a folder cannot be made below a file
        M.begin("x", "not a number", object())
        M.epoch("not an epoch", object(), object())
        M.end("nor this", object())
        M.epoch(1, 0.5)                                  # no network is open: ignored
        M.start(None)
        M.begin("y")

    def test_calls_before_begin_write_nothing(self):
        M.start(self.tmp)
        M.epoch(1, 0.5)
        M.end(1, 0.5)
        self.assertFalse((self.tmp / "live.jsonl").exists())

    def test_the_trainers_still_import_and_run_when_live_metrics_is_missing(self):
        """local_gpu_train.py is copied alone to another machine; its fallback must make the calls do nothing."""
        saved = sys.modules.get("live_metrics")
        sys.modules["live_metrics"] = None             # an import of it now raises ImportError
        try:
            spec = importlib.util.spec_from_file_location("local_gpu_train_alone", ROOT / "scripts/local_gpu_train.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.live.start("x")
            module.live.begin("x", 3, "m")
            module.live.epoch(1, 0.5, 0.5)
            module.live.end(1, 0.5)
        finally:
            if saved is None:
                sys.modules.pop("live_metrics", None)
            else:
                sys.modules["live_metrics"] = saved

    def test_every_hook_in_a_trainer_is_paired(self):
        """Each begin has an end and each trainer names its output folder: a hook left out would show nothing."""
        for name, begins in (("local_gpu_train.py", 1), ("structure_gpu_train.py", 2), ("eph_gpu.py", 1)):
            text = (ROOT / "scripts" / name).read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(r"\blive\.begin\(", text)), begins, name)
            self.assertEqual(len(re.findall(r"\blive\.end\(", text)), begins, name)
            self.assertGreaterEqual(len(re.findall(r"\blive\.epoch\(", text)), begins, name)
            self.assertGreaterEqual(len(re.findall(r"\blive\.start\(args\.out\)", text)), 1, name)


class RunState(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.run = self.tmp / "run-x"
        self.run.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def state(self, now, gpu=None):
        return D.RunView(self.run, gpu or FakeGpu()).state(now)

    def touch(self, path, t):
        os.utime(path, (t, t))

    def test_an_empty_or_missing_folder_waits(self):
        self.assertEqual(self.state(1000.0)["status"], "waiting")
        self.assertEqual(D.RunView(self.tmp / "not-there", FakeGpu()).state(1000.0)["status"], "waiting")

    def test_running_then_busy_then_quiet_then_idle(self):
        write_live(self.run / "A" / "live.jsonl", run_of("fold 0 seed 0", 1000.0, [0.9, 0.8, 0.7], done=False))
        last = 1012.0
        self.touch(self.run / "A" / "live.jsonl", last)        # the file's own time is part of "alive": put it on the fake clock
        self.assertEqual(self.state(last + 30)["status"], "running")
        self.assertEqual(self.state(last + 300, FakeGpu(util=90.0))["status"], "busy")
        self.assertEqual(self.state(last + 300, FakeGpu(util=2.0))["status"], "quiet")
        self.assertEqual(self.state(last + 300)["status"], "quiet")                       # no GPU numbers at all
        self.assertEqual(self.state(last + 5000, FakeGpu(util=90.0))["status"], "idle")   # busy for 80 min with no output
        # the file's own time counts too: the writer may be a trainer that never calls live.epoch
        self.touch(self.run / "A" / "live.jsonl", time.time())
        self.assertEqual(D.RunView(self.run, FakeGpu()).state(time.time() + 10)["status"], "running")

    def test_finished_only_when_the_marker_is_newer_than_everything_else(self):
        write_live(self.run / "live.jsonl", run_of("m", 1000.0, [0.9, 0.8]))
        self.assertEqual(self.state(1010.0)["status"], "running")
        (self.run / "summary.json").write_text('{"exit_code": 0}', encoding="utf-8")
        self.touch(self.run / "summary.json", 1020.0)
        self.touch(self.run / "live.jsonl", 1005.0)
        self.assertEqual(self.state(1030.0)["status"], "finished")
        # a resumed run writes again after the old summary: it is running again, not finished
        write_live(self.run / "live.jsonl", run_of("m2", 2000.0, [0.9], done=False))
        self.assertEqual(self.state(2020.0)["status"], "running")

    def test_a_plain_trainer_run_is_finished_when_its_run_json_lands_and_not_before(self):
        """local_gpu_train.py and structure_gpu_train.py write run.json last and no summary.json."""
        write_live(self.run / "live.jsonl", run_of("fold 0 seed 0", 1000.0, [0.9, 0.8]))
        self.touch(self.run / "live.jsonl", 1010.0)
        self.assertEqual(self.state(1015.0)["status"], "running")
        (self.run / "run.json").write_text("{}", encoding="utf-8")
        self.touch(self.run / "run.json", 1011.0)
        self.assertEqual(self.state(1015.0)["status"], "finished")
        self.assertEqual(self.state(1015.0)["current"]["label"], "fold 0 seed 0")        # the curve stays on show
        # a job folder's own run.json, one level down, is not the whole run's marker
        (self.run / "run.json").unlink()
        (self.run / "job").mkdir()
        (self.run / "job" / "run.json").write_text("{}", encoding="utf-8")
        self.touch(self.run / "job" / "run.json", 1011.0)
        self.assertEqual(self.state(1015.0)["status"], "running")

    def test_a_clock_that_runs_backwards_never_shows_a_negative_time(self):
        """Lines stamped after "now" (a clock set back, or a file copied from another machine) must not give -1 h."""
        write_live(self.run / "live.jsonl", run_of("m", 5000.0, [0.9, 0.8, 0.7], done=False))
        s = self.state(1000.0)
        self.assertGreaterEqual(s["current"]["elapsed_s"], 0)
        self.assertGreaterEqual(s["current"]["last_epoch_s"], 0)
        self.assertGreaterEqual(s["age_s"], 0)

    def test_current_network_is_the_one_with_the_newest_line_and_a_crashed_one_is_not_it(self):
        write_live(self.run / "A" / "live.jsonl", run_of("old crashed", 1000.0, [0.9, 0.8], done=False)
                   + run_of("fold 1 seed 2", 2000.0, [0.9, 0.5, 0.4, 0.45]))
        s = self.state(2030.0)
        self.assertEqual(s["current"]["label"], "fold 1 seed 2")
        self.assertTrue(s["current"]["done"])
        self.assertEqual(s["current"]["epochs"], [[1, 0.9], [2, 0.5], [3, 0.4], [4, 0.45]])
        self.assertEqual([r["label"] for r in s["recent"]], ["old crashed"])
        self.assertEqual(s["metric"], "validation BCE")
        self.assertEqual([f["l"] for f in s["finished"]], ["fold 1 seed 2"])             # the crashed one never finished

    def test_logs_fill_in_for_a_folder_without_live_numbers_and_share_copies_count_once(self):
        job = self.run / "S-cgcnn"
        job.mkdir()
        line = "05:26:10   fold 0 seed 0: best epoch 11 of 36, validation BCE 0.49613, 125.8 s\n"
        (job / "train.log").write_text(line + line.replace("seed 0", "seed 1"), encoding="utf-8")
        (self.run / "share" / "S-cgcnn").mkdir(parents=True)
        (self.run / "share" / "S-cgcnn" / "train.log").write_text(line, encoding="utf-8")   # overnight copies logs here
        (self.run / "driver.log").write_text(
            "2026-11-23 01:00:00 [start] S-cgcnn (attempt 1; about 3 min; 8.00 h left)\n", encoding="utf-8")
        s = self.state(time.time())
        self.assertEqual([f["l"] for f in s["finished"]], ["fold 0 seed 0", "fold 0 seed 1"])
        self.assertEqual(s["jobs"][0]["state"], "running")
        self.assertIsNone(s["current"])

    def test_no_log_text_reaches_the_page(self):
        secret = "C:\\Users\\someone\\private-runs"
        (self.run / "driver.log").write_text(
            f"2026-11-23 01:00:00 === overnight run, out {secret}\n"
            f"2026-11-23 01:00:01 [start] a (attempt 1; about 3 min; 8.00 h left)\n"
            f"2026-11-23 01:03:00 [FAILED] a (exit 1). Last lines of {secret}\\train.log:\n"
            "  candidate X has Tc 77 K\n", encoding="utf-8")
        (self.run / "log.txt").write_text(f"2026-11-23 01:00:00 wrote {secret}; candidate X Tc 77 K\n", encoding="utf-8")
        text = json.dumps(self.state(time.time()))
        for word in ("someone", "private-runs", "77 K", "candidate"):
            self.assertNotIn(word, text)

    def test_state_is_strict_json_and_names_the_folder_not_the_path(self):
        write_live(self.run / "live.jsonl", [{"t": 1.0, "event": "epoch", "label": "m", "epoch": 1, "val": None}])
        text = json.dumps(self.state(10.0), allow_nan=False)
        self.assertEqual(json.loads(text)["run"], "run-x")
        self.assertNotIn(str(self.tmp), text)

    def test_the_real_committed_runs_replay(self):
        """On copies whose files all carry one time: a checkout's file times are not stable (a pull may rewrite only
        some of the files), and the status rule compares them."""
        fixed = 1_700_000_000.0
        views = []
        for src in (OVERNIGHT, EPH):
            dst = self.tmp / src.name
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.npz"))
            for path in [dst, *dst.rglob("*")]:
                os.utime(path, (fixed, fixed))
            views.append(D.RunView(dst, FakeGpu()).state(fixed + 60))
        s, e = views
        self.assertEqual((s["status"], s["metric"], len(s["jobs"])), ("finished", "validation BCE", 26))
        self.assertEqual(len(s["finished"]), 321)
        json.dumps(s, allow_nan=False)
        self.assertEqual((e["status"], e["metric"], len(e["finished"])), ("finished", "validation MSE", 41))
        self.assertNotIn("Users", json.dumps(s) + json.dumps(e))

    def test_an_overnight_run_is_not_finished_because_its_summary_was_rewritten_after_a_job(self):
        """overnight_gpu.py rewrites share/summary.json after every job with "exit_code": null, then starts the next."""
        share = self.run / "share"
        share.mkdir()
        (share / "summary.json").write_text(json.dumps({"exit_code": None, "jobs": []}), encoding="utf-8")
        (self.run / "driver.log").write_text(
            "2026-11-23 01:00:00 [done] a: 1.0 min, mean validation BCE 0.5\n"
            "2026-11-23 01:00:00 [start] b (attempt 1; about 3 min; 7.00 h left)\n", encoding="utf-8")
        self.touch(share / "summary.json", 1000.0)
        self.touch(self.run / "driver.log", 1000.1)             # the next [start] follows the summary within a moment
        s = self.state(1020.0)
        self.assertEqual(s["status"], "running")
        self.assertEqual({j["name"]: j["state"] for j in s["jobs"]}, {"a": "done", "b": "running"})

    def test_a_summary_with_an_exit_code_finishes_the_run_whatever_the_code(self):
        for where in ("share/summary.json", "summary.json"):                    # a run folder; a copied share/ folder
            for code in (0, 1):
                shutil.rmtree(self.run)
                (self.run / Path(where).parent).mkdir(parents=True)
                (self.run / "driver.log").write_text(
                    "2026-11-23 01:00:00 [start] b (attempt 1; about 3 min; 7.00 h left)\n", encoding="utf-8")
                (self.run / where).write_text(json.dumps({"exit_code": code}), encoding="utf-8")
                self.touch(self.run / "driver.log", 1000.0)
                self.touch(self.run / where, 1000.2)
                self.assertEqual(self.state(1500.0)["status"], "finished", (where, code))

    def test_every_mix_of_what_a_run_folder_can_hold(self):
        """The status rule from each combination of its inputs: nothing, a marker alone, live numbers alone, both."""
        def fresh():
            shutil.rmtree(self.run)
            self.run.mkdir()
        self.assertEqual(self.state(2000.0)["status"], "waiting")                          # nothing at all
        fresh()
        (self.run / "run.json").write_text("{}", encoding="utf-8")                          # a marker and nothing else
        self.touch(self.run / "run.json", 1000.0)
        s = self.state(2000.0)
        self.assertEqual(s["status"], "finished")
        self.assertEqual(s["age_s"], 1000.0)                                               # it knows when it ended
        self.assertIsNone(s["current"])
        fresh()
        write_live(self.run / "live.jsonl", run_of("m", 900.0, [0.9], done=False))          # live numbers and no marker
        self.touch(self.run / "live.jsonl", 905.0)
        self.assertEqual(self.state(910.0)["status"], "running")
        (self.run / "run.json").write_text("{}", encoding="utf-8")                          # then the marker lands
        self.touch(self.run / "run.json", 906.0)
        self.assertEqual(self.state(910.0)["status"], "finished")
        fresh()
        (self.run / "summary.json").write_text('{"exit_code": null}', encoding="utf-8")     # a half-way summary alone
        self.touch(self.run / "summary.json", 1000.0)
        self.assertEqual(self.state(1010.0)["status"], "waiting")

    def test_a_line_dated_in_the_future_does_not_keep_the_run_running(self):
        """A time cannot pass the file's own last write by over 2 s: a clock set ahead and corrected, or a hostile line."""
        write_live(self.run / "live.jsonl", [{"t": 1e15, "event": "begin", "label": "m"},
                                             {"t": 1e15 + 1, "event": "epoch", "label": "m", "epoch": 1, "val": 0.5}])
        self.touch(self.run / "live.jsonl", 1000.0)
        later = 1000.0 + 30 * 86400
        s = self.state(later)
        self.assertEqual(s["status"], "idle")
        self.assertAlmostEqual(s["age_s"], later - 1002.0, delta=1.0)
        (self.run / "run.json").write_text("{}", encoding="utf-8")
        self.touch(self.run / "run.json", 1001.0)
        self.assertEqual(self.state(later)["status"], "finished")

    def test_when_clamped_times_tie_the_later_network_is_the_current_one(self):
        write_live(self.run / "live.jsonl", run_of("a", 1e15, [0.9], done=False) + run_of("b", 1e15 + 5, [0.8], done=False))
        self.touch(self.run / "live.jsonl", 1000.0)          # both networks' times are cut to the last write + 2 s
        self.assertEqual(self.state(1010.0)["current"]["label"], "b")

    def test_a_summary_without_an_exit_code_is_not_a_marker(self):
        """eph_gpu.py predict writes a summary.json that has no exit_code; so does anything unreadable."""
        write_live(self.run / "live.jsonl", run_of("m", 1000.0, [0.9], done=False))
        self.touch(self.run / "live.jsonl", 1000.0)
        for text in ('{"test_with_these_rows": {}}', "not json", "[1, 2]", ""):
            (self.run / "summary.json").write_text(text, encoding="utf-8")
            self.touch(self.run / "summary.json", 1000.5)
            self.assertEqual(self.state(1010.0)["status"], "running", text)

    @unittest.skipIf(os.name == "nt", "symbolic links need privileges on Windows")
    def test_a_link_is_not_followed_and_folders_deeper_than_three_are_not_searched(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        write_live(outside / "live.jsonl", run_of("elsewhere", 1000.0, [0.5]))
        os.symlink(outside, self.run / "linked")
        os.symlink(outside / "live.jsonl", self.run / "live.jsonl")
        write_live(self.run / "a" / "b" / "c" / "d" / "live.jsonl", run_of("too deep", 1000.0, [0.5]))
        write_live(self.run / "a" / "b" / "c" / "live.jsonl", run_of("deep enough", 1000.0, [0.5]))
        s = self.state(1020.0)
        self.assertEqual([f["l"] for f in s["finished"]], ["deep enough"])


class StaysLocal(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_git_ignores_live_jsonl_wherever_it_is(self):
        """A plain local_gpu_train.py folder is copied into data/benchmarks/local-gpu/ and committed whole."""
        inside = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=ROOT, capture_output=True)
        if inside.returncode != 0:
            self.skipTest("not a git work tree (a zip download)")
        for path in ("data/benchmarks/local-gpu/some-run/live.jsonl", "results/x/live.jsonl", "live.jsonl"):
            result = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
            self.assertEqual(result.returncode, 0, path)
        tracked = subprocess.run(["git", "ls-files", "*live.jsonl"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(tracked.stdout.strip(), "")


    def test_the_overnight_driver_does_not_copy_live_numbers_into_share(self):
        """share/ is what gets committed. live.jsonl is a working file for the dashboard and must stay on the machine."""
        import overnight_gpu as O
        from types import SimpleNamespace
        tmp = Path(tempfile.mkdtemp())
        try:
            run = O.Run(SimpleNamespace(out=tmp / "run", hours=1.0, profile="smoke"))
            run.write_summary = lambda: None
            job = tmp / "run" / "tab-x"
            job.mkdir()
            for name in ("live.jsonl", "run.json", "train.log", "oof.npz"):
                (job / name).write_text("{}", encoding="utf-8")
            run.publish({"name": "tab-x"})
            self.assertEqual(sorted(p.name for p in (tmp / "run" / "share" / "tab-x").iterdir()),
                             ["oof.npz", "run.json", "train.log"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Gpu(unittest.TestCase):
    def test_parse(self):
        got = D.GpuPoller.parse("NVIDIA GeForce RTX 5070 Laptop GPU, 87, 5321, 8151, 66, 74.50")
        self.assertEqual(got, {"name": "NVIDIA GeForce RTX 5070 Laptop GPU", "util": 87.0, "mem_used": 5321.0,
                               "mem_total": 8151.0, "temp": 66.0, "power": 74.5})
        got = D.GpuPoller.parse("Card, with comma, 5, 10, 20, [N/A], [N/A]")
        self.assertEqual((got["name"], got["util"], got["temp"], got["power"]), ("Card, with comma", 5.0, None, None))
        self.assertIsNone(D.GpuPoller.parse("garbage"))

    @unittest.skipIf(os.name == "nt", "the stub is a shell script")
    def test_sampling_with_a_stub_nvidia_smi(self):
        tmp = Path(tempfile.mkdtemp())
        old = os.environ["PATH"]
        try:
            exe = tmp / "nvidia-smi"
            exe.write_text("#!/bin/sh\necho 'Stub GPU, 91, 2000, 8000, 55, 100.0'\n", encoding="utf-8")
            exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
            os.environ["PATH"] = str(tmp) + os.pathsep + old
            poller = D.GpuPoller()
            poller.sample()
            poller.sample()
            snap = poller.snapshot()
            self.assertTrue(snap["available"])
            self.assertEqual((snap["name"], snap["util"], len(snap["history"])), ("Stub GPU", 91.0, 2))
            exe.write_text("#!/bin/sh\nexit 3\n", encoding="utf-8")                  # nvidia-smi fails
            poller.sample()
            self.assertEqual(poller.snapshot(), {"available": False})
            exe.unlink()                                                            # nvidia-smi is not there
            os.environ["PATH"] = str(tmp)
            poller.sample()
            self.assertEqual(poller.snapshot(), {"available": False})
        finally:
            os.environ["PATH"] = old
            shutil.rmtree(tmp, ignore_errors=True)


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        write_live(cls.tmp / "run" / "live.jsonl", run_of("fold 0 seed 0", time.time() - 20, [0.9, 0.7, 0.6], done=False))
        cls.server, cls.view = D.make_server(cls.tmp / "run", 0, FakeGpu(util=50.0))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def get(self, path, host=None, method="GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest(method, path, skip_host=True)
        conn.putheader("Host", host or f"localhost:{self.port}")
        conn.endheaders()
        response = conn.getresponse()
        body = response.read()
        headers = dict(response.getheaders())
        conn.close()
        return response.status, headers, body

    def test_it_listens_on_the_loopback_address_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_page_and_state(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertIn("default-src 'none'", headers["Content-Security-Policy"])
        self.assertNotIn(b"__POLL__", body)
        status, headers, body = self.get("/api/state?x=1")
        state = json.loads(body)
        self.assertEqual((status, state["run"], state["status"], state["current"]["label"]),
                         (200, "run", "running", "fold 0 seed 0"))
        self.assertEqual(state["gpu"]["util"], 50.0)

    def test_the_policy_allows_the_pages_own_script_by_hash_and_no_other_inline_script(self):
        import base64
        import hashlib
        status, headers, body = self.get("/")
        script = re.search(r"<script>(.*?)</script>", body.decode("utf-8"), re.S).group(1)
        digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
        directives = {d.split()[0]: d.split()[1:] for d in headers["Content-Security-Policy"].split("; ")}
        self.assertEqual(directives["script-src"], [f"'sha256-{digest}'"])       # no 'unsafe-inline' for scripts
        self.assertEqual(directives["default-src"], ["'none'"])
        self.assertEqual(body.decode("utf-8").count("<script"), 1)

    def test_nothing_else_is_served(self):
        for path in ("/etc/passwd", "/../../etc/passwd", "/api/state/..%2f..%2fetc%2fpasswd", "/live.jsonl",
                     "/run/live.jsonl", "/api", "/%2e%2e/", "/index.html", "/api/state/"):
            status, _, body = self.get(path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"fold 0", body, path)
        # Python's http.server turns a leading "//" into "/" before our code sees it (an open-redirect fix), so this
        # reaches the same fixed route: allowed, because it is still only the state JSON and never a file.
        status, _, body = self.get("//api/state")
        self.assertIn(status, (200, 404))
        if status == 200:
            self.assertEqual(json.loads(body)["run"], "run")

    def test_a_request_with_another_host_name_is_refused(self):
        """DNS rebinding: a web page on another site that points its name at 127.0.0.1 must not be able to read this."""
        for host in ("evil.example.com", f"evil.example.com:{self.port}", f"localhost.evil.com:{self.port}",
                     f"127.0.0.1:{self.port + 1}", "[::1]:80"):
            status, _, body = self.get("/api/state", host=host)
            self.assertEqual(status, 403, host)
            self.assertNotIn(b"fold 0", body)
        self.assertEqual(self.get("/api/state", host=f"127.0.0.1:{self.port}")[0], 200)
        self.assertEqual(self.get("/api/state", host="localhost")[0], 200)

    def test_it_only_answers_get_and_head(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("POST", "/api/state", body=b"x=1")
        self.assertEqual(conn.getresponse().status, 501)
        conn.close()
        status, _, body = self.get("/", method="HEAD")
        self.assertEqual((status, body), (200, b""))

    def test_a_port_that_does_not_exist_is_a_clear_refusal_not_a_traceback(self):
        for port in (-3, -1, 65536, 70000):            # a negative port must not slide up to 0, which means "any port"
            with self.assertRaises(SystemExit):
                D.make_server(self.tmp / "run", port, None, tries=2)

    def test_a_busy_port_moves_to_the_next_one_and_never_shares_it(self):
        if self.port > 65000:
            self.skipTest("too near the top of the port range to count upwards")
        taken, _ = D.make_server(self.tmp / "run", self.port, None, tries=5)
        try:
            self.assertNotEqual(taken.server_address[1], self.port)
            self.assertGreater(taken.server_address[1], self.port)
        finally:
            taken.server_close()

    def test_a_folder_that_breaks_the_reader_gives_an_error_page_not_a_dead_server(self):
        original = self.view._state
        self.view._state = lambda now: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            status, _, body = self.get("/api/state")
            self.assertEqual((status, json.loads(body)), (500, {"error": "RuntimeError"}))
        finally:
            self.view._state = original
        self.assertEqual(self.get("/api/state")[0], 200)


class Page(unittest.TestCase):
    def test_the_page_loads_nothing_from_the_internet(self):
        self.assertNotRegex(D.PAGE, r"(?i)(src|href)\s*=\s*[\"']?(https?:)?//")
        self.assertNotRegex(D.PAGE, r"(?i)@import|url\(\s*[\"']?https?:|<link|<img|<iframe|fetch\(\s*[\"']https?:")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_script_in_the_page_parses(self):
        script = re.search(r"<script>(.*)</script>", D.PAGE, re.S).group(1).replace("__POLL__", "2000")
        tmp = Path(tempfile.mkdtemp())
        try:
            path = tmp / "page.js"
            path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
