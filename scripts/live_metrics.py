"""Optional per-epoch reporting from the training scripts, read by ``scripts/live_dashboard.py``.

A trainer calls ``begin(label)`` before it trains a network, ``epoch(n, val)`` after each epoch and
``end(best_epoch, best_val)`` after it. Each call appends one JSON line to ``live.jsonl`` in the trainer's
output folder (``start(out_dir)`` names it, once, at the start of the run).

What it reports: the validation loss the script already computed, the epoch number and the time. It reports no
prediction, no candidate and no weights. It reads nothing back and returns nothing, so it cannot change a
result. Every failure here (a full disk, a read-only folder, a value that is not a number) is swallowed, so it
cannot stop a run either.

``RTSC_LIVE=0`` switches it off. ``RTSC_LIVE=<file>`` writes to that file instead of ``<out_dir>/live.jsonl``.

Standard library only, so the trainers that are copied alone to another machine can import it if it is next
to them. local_gpu_train.py and structure_gpu_train.py carry on without it if it is not (see the ``try`` at
their top); eph_gpu.py imports it directly and needs it.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

_path: Path | None = None
_label: str | None = None
_began: float | None = None


def start(out_dir) -> None:
    """Name the output folder of this run. Call once, before the first ``begin``."""
    global _path
    try:
        setting = os.environ.get("RTSC_LIVE", "")
        if setting == "0":
            _path = None
        elif setting:
            _path = Path(setting)
        else:
            _path = Path(out_dir) / "live.jsonl"
    except Exception:
        _path = None


def _write(record: dict) -> None:
    if _path is None:
        return
    try:
        record = {"t": round(time.time(), 3), **record}
        _path.parent.mkdir(parents=True, exist_ok=True)
        with open(_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, allow_nan=False) + "\n")
    except Exception:
        pass


def _number(value):
    """A float, or None for anything that is not a finite number (JSON has no NaN)."""
    try:
        number = float(value)
    except Exception:
        return None
    return number if math.isfinite(number) else None


def begin(label: str, max_epochs: int | None = None, metric: str = "validation loss") -> None:
    """A network is about to be trained. ``label`` says which (``"fold 0 seed 3"``, ``"member 7"``); ``metric``
    names the loss that ``epoch`` will report (``"validation BCE"``)."""
    global _label, _began
    try:
        _label, _began = str(label), time.time()
        _write({"event": "begin", "label": _label, "max_epochs": None if max_epochs is None else int(max_epochs),
                "metric": str(metric)})
    except Exception:
        _label, _began = None, None


def epoch(n: int, val, best=None) -> None:
    """Epoch ``n`` finished with validation loss ``val`` (``best`` is the lowest so far, if the caller has it)."""
    if _label is None:
        return
    try:
        _write({"event": "epoch", "label": _label, "epoch": int(n), "val": _number(val), "best": _number(best)})
    except Exception:
        pass


def end(best_epoch: int | None = None, best_val=None) -> None:
    """The network is finished: it stopped early, or used all its epochs."""
    global _label, _began
    if _label is None:
        return
    try:
        seconds = None if _began is None else round(time.time() - _began, 1)
        _write({"event": "end", "label": _label, "best_epoch": None if best_epoch is None else int(best_epoch),
                "best_val": _number(best_val), "seconds": seconds})
    except Exception:
        pass
    _label, _began = None, None
