#!/usr/bin/env python3
"""Overnight GPU run: learn the calculated electron-phonon coupling from crystal structures (plan: docs/eph-surrogate.md).

The targets are calculations, not measurements: Alexandria's 2025.08.11 phonon release (QE DFPT, PBEsol, CC BY 4.0),
reduced by scripts/alexandria_eph_2025.py. A network that reproduces them cheaply can rank the 27,000 Materials Project
metals by what a Hazel calculation would probably say, before any Hazel time is spent.

    python scripts/eph_gpu.py export                                   # here: writes data/processed/local-gpu/eph.npz
    python scripts/eph_gpu.py train data/processed/local-gpu/eph.npz --out runs/eph-YYYYMMDD --hours 6 --device cuda
    python scripts/eph_gpu.py train ... --profile smoke --device cpu   # two tiny members, about a minute
    python scripts/eph_gpu.py export-weak                              # here: the 447 weak-coupling rows, as a bundle
    python scripts/eph_gpu.py export-check data/raw/local/hazel-eph-X  # our own phonon runs, as a bundle for predict
    python scripts/eph_gpu.py export --extra-records data/raw/local/hazel-eph-X    # the rows above plus our own runs
    python scripts/eph_gpu.py predict data/benchmarks/local-gpu/eph-weak.npz --run runs/eph-YYYYMMDD \
        --train-bundle data/processed/local-gpu/eph.npz --out runs/eph-YYYYMMDD/weak --device cuda

The folder of our own runs is made by scripts/bridge_phonon_records.py, which decides what counts. Such rows are
private: a bundle that holds them says so (private_rows), train and predict then want an --out whose name starts with
hazel-eph- and print counts and file names only, and scripts/check_hazel_privacy.py refuses that name and the result
files' private_rows line in a commit. Scripts that write files from a run's predictions ask run_note() first.

predict scores any bundle with pred_* keys using a finished run's five chosen networks. It takes the target scaling
and the per-graph input scaling from the training bundle, so its outputs are exactly what the run itself would give.

Rows: dynamically stable entries with a Tc, without the flags of docs/alexandria-eph-2025.json (lambda > 5 or
omega_log < 100 K). Since 2026-11-28, export also keeps the 447 stable entries whose coupling is too weak for the
Allen-Dynes formula to give a Tc (lambda <= 0.2, no Tc), at Tc = 0; --weak exclude rebuilds the bundle of the
2026-11-27 run, which left them out (docs/eph-surrogate.md, "Correction and a gap"). Targets: lambda, ln(omega_log / K) and ln(1 + Tc), Tc by Allen-Dynes at mu* = 0.10.
Split, fixed at export: whole chemical systems (element sets) go to fit (75%), validation (10%) or test (15%), by a
hash of the element set, so no test compound has a sibling of the same elements in training.

The train command trains networks one after another until the time is used: first different settings, then more seeds
of the three best. Members are chosen on validation rows only. The five best are averaged; the test rows are scored once,
at the end, and the candidates are predicted (in a smoke run, validation rows stand in for the test rows). Each finished member is saved, so a stopped run resumes where it was.
Outputs in --out/share (predictions and logs, no weights) are what to commit: copy them to data/benchmarks/local-gpu/.

Time is counted as training time, not wall time: the script asks Windows not to sleep, and if the machine sleeps anyway
(a closed lid), the gap is charged as one ordinary epoch, so the budget is not used up while nothing trains. Keep the
lid open, or set "When I close the lid" to "Do nothing" while plugged in. A finished run (share/result.json) refuses to
train or score again: the test rows are scored once.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import live_metrics as live  # noqa: E402  (numbers for scripts/live_dashboard.py; changes no result)

EPH = ROOT / "data/processed/alexandria-eph-2025"
STRUCTURE_BUNDLE = ROOT / "data/processed/local-gpu/structures.npz"   # its graph store and candidate lists are reused
OUT = ROOT / "data/processed/local-gpu/eph.npz"
PRIVATE_PREFIX = "hazel-eph-"      # names every file and folder made from our own runs; the privacy check refuses it
TARGETS = ["lambda", "ln_wlog_k", "ln1p_tc_ad_mu010"]
TC = 2                                                   # column of ln(1 + Tc): what members are chosen on
ENSEMBLE = 5
GRID = {"conv": [3, 4, 5, 6], "hidden": [128, 192, 256], "lr": [1e-3, 5e-4, 2e-3], "batch": [64, 128, 256],
        "dropout": [0.0, 0.1], "weight_decay": [1e-5, 1e-4]}


def split_of(composition: str) -> str:
    """fit, valid or test for a whole element set, from a hash, so the split never depends on row order."""
    elements = ",".join(sorted(part.split(":")[0] for part in composition.split(";")))
    u = int(hashlib.sha256(elements.encode()).hexdigest()[:12], 16) / 16 ** 12
    return "test" if u < 0.15 else "valid" if u < 0.25 else "fit"


# ---------------------------------------------------------------------------
# Export (needs pymatgen; runs where the Alexandria reduction is)

def _graph(args):
    import structure_gpu as G
    from pymatgen.core import Structure
    structure, index = args
    try:
        return G.graph_of(Structure.from_dict(structure), index)
    except (KeyError, ValueError):
        return None


WEAK_LAMBDA = 0.2
WEAK_BUNDLE = ROOT / "data/benchmarks/local-gpu/eph-weak.npz"


def read_rows(weak: str = "include", folder: Path | None = None) -> dict[str, tuple[str, list[float]]]:
    """mat_id -> (composition, targets). weak: "include" (Tc = 0 for stable entries too weak for a Tc), "exclude"
    (the 2026-11-27 rows), or "only" (just those weak entries). folder: another table in the release's format."""
    import csv
    import gzip
    rows = {}
    for r in csv.DictReader(gzip.open((folder or EPH) / "table.csv.gz", "rt", newline="", encoding="utf-8")):
        if r["imag"] != "False" or not (r["lambda"] and r["wlog_k"]):
            continue
        lam, wlog = float(r["lambda"]), float(r["wlog_k"])
        if not (math.isfinite(lam) and math.isfinite(wlog)) or lam > 5 or wlog < 100:
            continue
        has_tc = bool(r["tc_allen_dynes_mu010"])
        if not has_tc and lam > WEAK_LAMBDA:
            continue
        if (weak == "exclude" and not has_tc) or (weak == "only" and has_tc):
            continue
        tc = float(r["tc_allen_dynes_mu010"]) if has_tc else 0.0
        rows[r["mat_id"]] = (r["composition"], [lam, math.log(wlog), math.log1p(max(tc, 0.0))])
    return rows


def graphs_for(rows: dict, index: dict, workers: int, folder: Path | None = None) -> list[tuple[str, dict]]:
    import gzip
    from multiprocessing import Pool
    structures = {}
    for path in sorted((folder or EPH).glob("structures-*.jsonl.gz")):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            d = json.loads(line)
            if d["mat_id"] in rows:
                structures[d["mat_id"]] = d["structure"]
    ids = sorted(set(rows) & set(structures))
    with Pool(workers) as pool:
        made = pool.map(_graph, [(structures[i], index) for i in ids], chunksize=50)
    return [(i, g) for i, g in zip(ids, made) if g is not None]


def cmd_export_weak(workers: int) -> dict:
    """The stable entries too weak for an Allen-Dynes Tc, as a small bundle for the predict command (committed)."""
    import structure_gpu as G
    old = np.load(STRUCTURE_BUNDLE, allow_pickle=False)
    index = {str(s): i for i, s in enumerate(old["elem_symbols"])}
    rows = read_rows("only")
    kept = graphs_for(rows, index, workers)
    bundle = G.stack_graphs([g for _, g in kept])
    bundle.update({"elem_features": old["elem_features"], "elem_symbols": old["elem_symbols"],
                   "cutoff_angstrom": old["cutoff_angstrom"], "max_neighbors": old["max_neighbors"],
                   "pred_graph": np.arange(len(kept), dtype=np.int32), "pred_ids": np.array([i for i, _ in kept]),
                   "pred_composition": np.array([rows[i][0] for i, _ in kept]),
                   "pred_targets": np.array([rows[i][1] for i, _ in kept], np.float32),
                   "pred_split": np.array([split_of(rows[i][0]) for i, _ in kept]), "target_names": np.array(TARGETS)})
    WEAK_BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(WEAK_BUNDLE, **bundle)
    report = {"rows": len(kept), "without_graph": len(rows) - len(kept),
              "split": {s: int((bundle["pred_split"] == s).sum()) for s in ("fit", "valid", "test")},
              "lambda_max": round(float(bundle["pred_targets"][:, 0].max()), 4),
              "sha256": hashlib.sha256(WEAK_BUNDLE.read_bytes()).hexdigest()}
    print(json.dumps(report, indent=1))
    return report


def cmd_export_check(folder: Path, workers: int) -> dict:
    """Our own runs (scripts/bridge_phonon_records.py, <folder>/check) as a bundle for predict: calculation against
    prediction, nothing trained. The split is "check", so predict never adds these rows to a run's test rows."""
    import structure_gpu as G
    table = np.load(WEAK_BUNDLE, allow_pickle=False)           # committed; it holds the same element table
    rows = read_rows("include", folder / "check")
    kept = graphs_for(rows, {str(s): i for i, s in enumerate(table["elem_symbols"])}, workers, folder / "check")
    if not kept:
        raise SystemExit(f"{folder / 'check'} gave no row with a graph")
    bundle = G.stack_graphs([g for _, g in kept])
    bundle.update({k: table[k] for k in ("elem_features", "elem_symbols", "cutoff_angstrom", "max_neighbors")})
    bundle.update({"pred_graph": np.arange(len(kept), dtype=np.int32), "pred_ids": np.array([i for i, _ in kept]),
                   "pred_composition": np.array([rows[i][0] for i, _ in kept]),
                   "pred_targets": np.array([rows[i][1] for i, _ in kept], np.float32),
                   "pred_split": np.array(["check"] * len(kept)), "target_names": np.array(TARGETS),
                   "private_rows": np.int64(len(kept))})
    out = folder / f"{PRIVATE_PREFIX}check.npz"
    np.savez_compressed(out, **bundle)
    report = {"rows": len(kept), "without_graph": len(rows) - len(kept), "bundle": str(out)}
    print(json.dumps(report, indent=1))
    return report


def extra_rows(folder: Path, held: dict) -> dict:
    """Our own runs that may train (<folder>/train), checked again here: never a row whose element set is held out."""
    rows = read_rows("include", folder / "train")
    if not rows:
        raise SystemExit(f"{folder / 'train'} holds no row that may train")
    for i, (composition, _) in rows.items():
        if i in held or split_of(composition) != "fit":
            raise SystemExit(f"{i} may not train: its id is taken, or its element set is held out for validation or test")
    return rows


def private_rows(*bundles) -> int:
    return sum(int(b["private_rows"]) for b in bundles if "private_rows" in b.files)


def need_private_out(out: Path, *bundles) -> int:
    """How many private rows the bundles hold; with any, the output folder must carry the name the privacy check refuses.
    A network trained on such a row nearly repeats its label, so the candidate predictions of its share/ are private too."""
    n = private_rows(*bundles)
    if n and not out.name.startswith(PRIVATE_PREFIX):
        raise SystemExit(f"the bundle holds {n} private rows: use an --out whose last part starts with {PRIVATE_PREFIX}")
    return n


def run_note(folder: Path, note: str, *outputs: Path) -> dict:
    """A finished run's own note (result.json, run.json or summary.json), for a script that writes files from the run's
    predictions; called before anything is written. Exits when the run saw private rows and an output lacks the guarded
    name, and when the note is missing: a copied share/ folder can lose it, and nothing else in it says it is private."""
    path = folder / note
    if not path.is_file():
        raise SystemExit(f"{folder} has no {note}: nothing says whether the run saw private rows, so nothing is written from it")
    found = json.loads(path.read_text(encoding="utf-8"))
    if found.get("private_rows") and not (outputs and all(o.name.startswith(PRIVATE_PREFIX) for o in outputs)):
        raise SystemExit(f"the run in {folder} saw private rows: what is made from it needs names that start with "
                         f"{PRIVATE_PREFIX}, and this command writes other names")
    return found


def cmd_export(workers: int, weak: str = "include", extra: Path | None = None) -> dict:
    import structure_gpu as G

    old = dict(np.load(STRUCTURE_BUNDLE, allow_pickle=False))
    symbols = [str(s) for s in old["elem_symbols"]]
    index = {s: i for i, s in enumerate(symbols)}
    rows = read_rows(weak)
    kept = graphs_for(rows, index, workers)
    ours = extra_rows(extra, rows) if extra else {}
    if ours:
        kept += graphs_for(ours, index, workers, extra / "train")
        rows.update(ours)
    ids, target = sorted(rows), OUT.with_name(f"{PRIVATE_PREFIX}train.npz") if ours else OUT
    n_old = len(old["graph_sites"])
    old_graphs = [{"species": old["node_species"][old["node_offsets"][k]:old["node_offsets"][k + 1]],
                   "occ": old["node_occ"][old["node_offsets"][k]:old["node_offsets"][k + 1]],
                   "src": old["edge_src"][old["edge_offsets"][k]:old["edge_offsets"][k + 1]],
                   "dst": old["edge_dst"][old["edge_offsets"][k]:old["edge_offsets"][k + 1]],
                   "dist": old["edge_dist"][old["edge_offsets"][k]:old["edge_offsets"][k + 1]],
                   "volume_per_atom": old["graph_volume_per_atom"][k], "sites": old["graph_sites"][k]}
                  for k in range(n_old)]
    bundle = G.stack_graphs(old_graphs + [g for _, g in kept])
    bundle.update({k: v for k, v in old.items() if k.startswith("cand_") and not k.endswith("_X")})
    bundle.update({"elem_features": old["elem_features"], "elem_symbols": old["elem_symbols"],
                   "cutoff_angstrom": old["cutoff_angstrom"], "max_neighbors": old["max_neighbors"],
                   "eph_graph": np.arange(n_old, n_old + len(kept), dtype=np.int32),
                   "eph_ids": np.array([i for i, _ in kept]),
                   "eph_composition": np.array([rows[i][0] for i, _ in kept]),
                   "eph_targets": np.array([rows[i][1] for i, _ in kept], np.float32),
                   "eph_split": np.array([split_of(rows[i][0]) for i, _ in kept]),
                   "eph_target_names": np.array(TARGETS)})
    if ours:
        bundle["private_rows"] = np.int64(sum(i in ours for i, _ in kept))
    target.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(target, **bundle)
    split = bundle["eph_split"]
    tc = np.expm1(bundle["eph_targets"][:, TC])
    report = {"rows": len(kept), "weak": weak, "without_graph": len(ids) - len(kept),
              "split": {s: int((split == s).sum()) for s in ("fit", "valid", "test")},
              "test_tc_at_least_10k": int(((split == "test") & (tc >= 10)).sum()),
              "test_mae_of_fit_median_k": round(float(np.mean(np.abs(tc[split == "test"] - np.median(tc[split == "fit"])))), 3),
              "candidates": {k[5:-6]: int(len(v)) for k, v in bundle.items() if k.startswith("cand_") and k.endswith("_graph")},
              "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    if ours:
        report.update({"private_rows": int(bundle["private_rows"]), "bundle": str(target)})
        del report["test_mae_of_fit_median_k"]                      # an error of a private bundle: not for the screen
    print(json.dumps(report, indent=1))
    return report


# ---------------------------------------------------------------------------
# Training (numpy and PyTorch only; runs on the owner's GPU)

def ranks(x: np.ndarray) -> np.ndarray:
    """0-based ranks, ties given their average rank."""
    order = np.argsort(x, kind="stable")
    xs, r, i = x[order], np.empty(len(x)), 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]:
            j += 1
        r[order[i:j + 1]] = (i + j) / 2
        i = j + 1
    return r


def auc(y: np.ndarray, score: np.ndarray) -> float:
    pos, neg = y.sum(), (1 - y).sum()
    if pos == 0 or neg == 0:
        return float("nan")
    return float((ranks(score)[y == 1].sum() - pos * (pos - 1) / 2) / (pos * neg))


def glob_stats(bundle) -> tuple[np.ndarray, np.ndarray]:
    """Mean and spread of the two per-graph inputs (ln volume per atom, ln sites), computed as S.Graphs does."""
    g = np.stack([np.log(bundle["graph_volume_per_atom"].astype(np.float64)),
                  np.log(bundle["graph_sites"].astype(np.float64))], axis=1)
    sd = g.std(axis=0)
    return g.mean(axis=0), np.where(sd > 0, sd, 1.0)


def rescale_glob(torch, graphs, bundle, reference, device) -> None:
    """Give graphs of a new bundle the per-graph input scaling of the bundle the networks were trained on."""
    mean, sd = glob_stats(reference)
    g = np.stack([np.log(bundle["graph_volume_per_atom"].astype(np.float64)),
                  np.log(bundle["graph_sites"].astype(np.float64))], axis=1)
    graphs.glob = torch.as_tensor(((g - mean) / sd).astype(np.float32), device=device)


def member_outputs(torch, S, graphs, elem, members_dir: Path, chosen: list[dict], gids: np.ndarray,
                   mean: np.ndarray, std: np.ndarray, device) -> np.ndarray:
    """members x rows x targets, in target units, for graphs gids of `graphs`."""
    outs = []
    for m in chosen:
        ns = SimpleNamespace(conv=m["config"]["conv"], hidden=m["config"]["hidden"], embed=64, rbf=41, cutoff=8.0)
        enc = S.build_encoder(torch, elem, ns).to(device)
        head = torch.nn.Sequential(torch.nn.Linear(enc.out_dim, 128), torch.nn.SiLU(),
                                   torch.nn.Dropout(m["config"]["dropout"]), torch.nn.Linear(128, len(TARGETS))).to(device)
        saved = torch.load(members_dir / f"{m['index']:03d}.pt", map_location=device)
        enc.load_state_dict(saved["encoder"]); head.load_state_dict(saved["head"])
        enc.eval(); head.eval()
        G = torch.as_tensor(np.asarray(gids).astype(np.int64), device=device)
        with torch.no_grad():
            out = torch.cat([head(enc(graphs.batch(G[s:s + 1024]))) for s in range(0, len(G), 1024)])
        outs.append(out.cpu().numpy() * std + mean)
    return np.stack(outs)


def configs(seed: int) -> list[dict]:
    """Every combination of GRID once, in a seeded random order."""
    combos = [dict(zip(GRID, values)) for values in itertools.product(*GRID.values())]
    order = np.random.default_rng(seed).permutation(len(combos))
    return [combos[k] for k in order]


def keep_awake(on: bool) -> None:
    """Windows only: ask the system not to sleep while this runs (the display may still turn off)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0))
    except Exception:  # noqa: BLE001 - never let this stop a run
        pass


class Clock:
    """Training time spent, across sessions. A step far longer than the usual epoch (the machine slept) counts as one
    usual epoch, so a sleep cannot use up the budget."""

    def __init__(self, spent: float, budget: float, say=print):
        self.spent, self.budget, self.say = spent, budget, say
        self.last, self.epochs = time.time(), []

    def charge(self, dt: float, epoch: bool) -> float:
        typical = float(np.median(self.epochs[-50:])) if len(self.epochs) >= 5 else None
        if typical is not None and dt > max(10 * typical, 120.0):
            self.say(f"a {dt / 60:.1f} min gap (the machine slept?) is counted as {typical:.0f} s")
            dt = typical
        if epoch:
            self.epochs.append(dt)
        self.spent += dt
        return dt

    def tick(self, epoch: bool = False) -> float:
        now = time.time()
        dt, self.last = now - self.last, now
        return self.charge(dt, epoch)

    def left(self) -> float:
        return self.budget - self.spent


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def train_member(torch, S, graphs, elem, cfg, seed, data, max_epochs, patience, clock, device, label="member"):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    ns = SimpleNamespace(conv=cfg["conv"], hidden=cfg["hidden"], embed=64, rbf=41, cutoff=8.0)
    encoder = S.build_encoder(torch, elem, ns).to(device)
    head = torch.nn.Sequential(torch.nn.Linear(encoder.out_dim, 128), torch.nn.SiLU(), torch.nn.Dropout(cfg["dropout"]),
                               torch.nn.Linear(128, len(TARGETS))).to(device)
    params = list(encoder.parameters()) + list(head.parameters())
    opt = torch.optim.AdamW(params, lr=cfg["lr"], weight_decay=cfg["weight_decay"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max_epochs)
    G, Y = data["G"], data["Y"]

    def predict(idx):
        encoder.eval(); head.eval()
        with torch.no_grad():
            return torch.cat([head(encoder(graphs.batch(G[idx[s:s + 1024]]))) for s in range(0, len(idx), 1024)])

    best, best_tc, best_state, best_epoch, waited, epoch = float("inf"), float("inf"), None, 0, 0, 0
    live.begin(label, max_epochs, "validation MSE")
    for epoch in range(1, max_epochs + 1):
        encoder.train(); head.train()
        perm = torch.as_tensor(rng.permutation(data["fit"]), device=device)
        for s in range(0, len(perm), cfg["batch"]):
            idx = perm[s:s + cfg["batch"]]
            if len(idx) < 2:
                continue
            loss = torch.nn.functional.mse_loss(head(encoder(graphs.batch(G[idx]))), Y[idx])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 5.0)
            opt.step()
        sched.step()
        out = predict(data["valid_t"])
        err = (out - Y[data["valid_t"]]) ** 2
        val, val_tc = float(err.mean()), float(err[:, TC].mean())
        live.epoch(epoch, val, min(best, val), model=(encoder, head))
        live.plan(left_s=clock.left())
        if val < best - 1e-5:
            best, best_tc, best_epoch, waited = val, val_tc, epoch, 0
            best_state = {"encoder": {k: v.detach().cpu().clone() for k, v in encoder.state_dict().items()},
                          "head": {k: v.detach().cpu().clone() for k, v in head.state_dict().items()}}
        else:
            waited += 1
        clock.tick(epoch=True)
        if waited >= patience or clock.left() < 300:
            break
    live.end(best_epoch, best)
    return {"best_state": best_state, "valid_mse": round(best, 5), "valid_mse_tc": round(best_tc, 5),
            "best_epoch": best_epoch, "epochs_run": epoch}, (encoder, head)


def cmd_train(args) -> int:
    import torch

    import structure_gpu_train as S

    b = np.load(args.bundle, allow_pickle=False)
    private = need_private_out(args.out, b)
    if not private:                                         # a private run writes no live.jsonl and reaches no phone display
        live.start(args.out)
    device = S.pick_device(torch, args.device)
    sha = hashlib.sha256(args.bundle.read_bytes()).hexdigest()
    if args.expect_sha256 and sha != args.expect_sha256.strip().lower():
        raise SystemExit(f"bundle sha256 {sha} is not the expected {args.expect_sha256}")
    graphs = S.Graphs(torch, b, device)
    elem = b["elem_features"]
    split, raw = b["eph_split"], b["eph_targets"].astype(np.float64)
    fit, valid, test = (np.flatnonzero(split == s) for s in ("fit", "valid", "test"))
    smoke = args.profile == "smoke"
    if smoke:                                    # a rehearsal never touches the test rows: it scores validation rows
        fit, valid = fit[:400], valid[:100]
        test = valid
    if (args.out / "share" / "result.json").is_file():
        raise SystemExit(f"{args.out} is finished (share/result.json exists): the test rows are scored once")
    mean, std = raw[fit].mean(axis=0), raw[fit].std(axis=0)
    data = {"G": torch.as_tensor(b["eph_graph"].astype(np.int64), device=device),
            "Y": torch.as_tensor(((raw - mean) / std).astype(np.float32), device=device),
            "fit": fit, "valid_t": torch.as_tensor(valid, device=device)}
    members_dir = args.out / "members"
    members_dir.mkdir(parents=True, exist_ok=True)
    share = args.out / "share"
    share.mkdir(exist_ok=True)
    log_path = share / "log.txt"

    def say(message: str, instead: str = "") -> None:            # instead: what the screen shows of a private run
        S.log(instead if private and instead else message)
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")

    state_path = args.out / "state.json"
    settings = {"profile": args.profile, "bundle_sha256": sha, "seed": args.seed, "epochs": args.epochs,
                "patience": args.patience}
    state = json.loads(state_path.read_text()) if state_path.is_file() else {"spent_s": 0.0, "settings": settings}
    if state.get("settings") != settings:                           # a resume must continue the same run
        raise SystemExit(f"{args.out} was started with {state.get('settings')}, not {settings}: use a new --out")
    budget = args.hours * 3600.0
    max_epochs, patience, max_members = (2, 1, 2) if smoke else (args.epochs, args.patience, 10 ** 6)
    grid = configs(args.seed)
    say(f"device {device}; {len(fit)} fit, {len(valid)} validation, {len(test)} test rows; budget {args.hours} h, "
        f"{state['spent_s'] / 3600:.2f} h already spent")

    def done_members():
        found = []
        for path in members_dir.glob("*.json"):
            try:
                m = json.loads(path.read_text())
                if (members_dir / f"{m['index']:03d}.pt").is_file():
                    found.append(m)
                    continue
            except (ValueError, KeyError):
                pass
            say(f"{path.name} is unreadable or has no weights: that member is trained again")
        return sorted(found, key=lambda m: m["index"])

    clock = Clock(state["spent_s"], budget, say)
    while True:
        clock.tick()
        members = done_members()
        typical = float(np.median([m["minutes"] for m in members])) * 60 if members else 0.0
        if len(members) >= max_members or clock.spent + 1.2 * typical + 600 > budget:
            break
        done = {m["index"] for m in members}
        i = min(set(range(len(members) + 1)) - done)
        if clock.spent < 0.5 * budget or len(members) < 3:          # explore settings, one seed each
            cfg, phase = grid[i % len(grid)], "explore"
        else:                                                       # more seeds of the three best settings
            explored = sorted((m for m in members if m["phase"] == "explore"), key=lambda m: m["valid_mse_tc"])[:3]
            cfg, phase = explored[i % len(explored)]["config"], "seeds"
        before = clock.spent
        result, _ = train_member(torch, S, graphs, elem, cfg, args.seed * 1000 + i, data, max_epochs, patience,
                                 clock, device, label=f"member {i} ({phase})")
        tmp = members_dir / f"{i:03d}.pt.tmp"
        torch.save(result.pop("best_state"), tmp)
        os.replace(tmp, members_dir / f"{i:03d}.pt")
        clock.tick()
        record = {"index": i, "phase": phase, "config": cfg, **result, "minutes": round((clock.spent - before) / 60, 2)}
        write_atomic(members_dir / f"{i:03d}.json", json.dumps(record) + "\n")
        state["spent_s"] = clock.spent
        write_atomic(state_path, json.dumps(state) + "\n")
        say(f"member {i} ({phase}) {cfg}: validation MSE {result['valid_mse']:.4f}, Tc column "
            f"{result['valid_mse_tc']:.4f}, {record['minutes']} min", f"member {i} finished, {record['minutes']} min")

    members = done_members()
    if not members:
        raise SystemExit("no member finished")
    chosen = sorted(members, key=lambda m: m["valid_mse_tc"])[:ENSEMBLE]

    def ensemble(gids: np.ndarray) -> np.ndarray:                  # members x rows x targets, in target units
        return member_outputs(torch, S, graphs, elem, members_dir, chosen, gids, mean, std, device)

    test_out = ensemble(b["eph_graph"][test])                       # the one scoring of the test rows
    pred, spread = test_out.mean(axis=0), test_out[:, :, TC].std(axis=0)
    tc_true, tc_pred = np.expm1(raw[test, TC]), np.clip(np.expm1(pred[:, TC]), 0.0, None)   # Tc is never negative
    tc_fit_median = float(np.median(np.expm1(raw[fit, TC])))
    result = {"plan": "docs/eph-surrogate.md", "bundle_sha256": sha, "profile": args.profile, **S.device_info(torch, device),
              "rows": {"fit": int(len(fit)), "valid": int(len(valid)), "test": int(len(test))},
              "members_trained": len(members), "ensemble": [m["index"] for m in chosen],
              "hours_spent": round(json.loads(state_path.read_text())["spent_s"] / 3600, 2),
              "test": {"tc_mae_k": round(float(np.mean(np.abs(tc_pred - tc_true))), 3),
                       "tc_mae_k_fit_median_baseline": round(float(np.mean(np.abs(tc_fit_median - tc_true))), 3),
                       "tc_spearman": round(float(np.corrcoef(ranks(tc_pred), ranks(tc_true))[0, 1]), 4),
                       "auc_tc_at_least_10k": round(auc((tc_true >= 10).astype(float), tc_pred), 4),
                       "auc_tc_at_least_20k": round(auc((tc_true >= 20).astype(float), tc_pred), 4),
                       "lambda_mae": round(float(np.mean(np.abs(pred[:, 0] - raw[test, 0]))), 4),
                       "ln_wlog_mae": round(float(np.mean(np.abs(pred[:, 1] - raw[test, 1]))), 4)}}
    if private:
        result["private_rows"] = private
    names = np.array(TARGETS)
    np.savez_compressed(share / "test_predictions.npz", ids=b["eph_ids"][test], true=raw[test], pred=pred,
                        ln1p_tc_spread=spread, target_names=names)
    # For marking candidates unlike the training rows: their size, and how often their rarest element is in fit rows
    node_graph = np.repeat(np.arange(len(b["graph_sites"])), np.diff(b["node_offsets"]))
    present = b["node_occ"].astype(np.float32) > 0
    pairs = np.unique(np.stack([np.repeat(node_graph, 4)[present.ravel()], b["node_species"].ravel()[present.ravel()]], 1), axis=0)
    fit_graphs = np.zeros(len(b["graph_sites"]), bool)
    fit_graphs[b["eph_graph"][fit]] = True
    element_fit_count = np.bincount(pairs[fit_graphs[pairs[:, 0]], 1], minlength=len(elem))
    result["fit_max_sites"] = int(b["graph_sites"][b["eph_graph"][fit]].max())
    for key in (k for k in b.files if k.startswith("cand_") and k.endswith("_graph")):
        name = key[5:-6]
        gids = b[key][:200] if smoke else b[key]
        out = ensemble(gids)
        rarest = np.full(len(gids), np.iinfo(np.int64).max)
        mine = np.isin(pairs[:, 0], gids)
        position = {g: k for k, g in enumerate(gids)}
        for g, species in pairs[mine]:
            k = position[g]
            rarest[k] = min(rarest[k], element_fit_count[species])
        np.savez_compressed(share / f"candidates_{name}.npz", keys=b[f"cand_{name}_keys"][:len(gids)], pred=out.mean(axis=0),
                            ln1p_tc_spread=out[:, :, TC].std(axis=0), target_names=names,
                            sites=b["graph_sites"][gids], rarest_element_fit_graphs=rarest)
        result[f"candidates_{name}"] = int(len(gids))
    write_atomic(share / "members.json", json.dumps(members, indent=1) + "\n")
    write_atomic(share / "result.json", json.dumps(result, indent=1) + "\n")
    say(json.dumps(result["test"]), f"{private} private rows; the scores are in {share / 'result.json'}")
    return 0


def cmd_predict(args) -> int:
    """Score a bundle's pred_* graphs with a finished run's chosen networks. Reported-only: it changes no scoring."""
    import torch

    import structure_gpu_train as S

    device = S.pick_device(torch, args.device)
    run = args.run
    result = json.loads((run / "share" / "result.json").read_text())
    state = json.loads((run / "state.json").read_text())
    train_sha = hashlib.sha256(args.train_bundle.read_bytes()).hexdigest()
    if train_sha != result["bundle_sha256"]:
        raise SystemExit(f"{args.train_bundle} (sha256 {train_sha[:12]}...) is not the bundle {run} was trained on")
    train, b = np.load(args.train_bundle, allow_pickle=False), np.load(args.bundle, allow_pickle=False)
    private = need_private_out(args.out, train, b)
    if not np.array_equal(train["elem_symbols"], b["elem_symbols"]) or not np.allclose(train["elem_features"], b["elem_features"]):
        raise SystemExit("the bundle's element table differs from the training bundle's")
    fit = np.flatnonzero(train["eph_split"] == "fit")
    if state.get("settings", {}).get("profile") == "smoke":
        fit = fit[:400]
    raw = train["eph_targets"].astype(np.float64)
    mean, std = raw[fit].mean(axis=0), raw[fit].std(axis=0)      # the run's own target scaling
    graphs = S.Graphs(torch, b, device)
    rescale_glob(torch, graphs, b, train, device)                 # and its per-graph input scaling
    members = {m["index"]: m for m in json.loads((run / "share" / "members.json").read_text())}
    chosen = [members[i] for i in result["ensemble"]]
    out = member_outputs(torch, S, graphs, train["elem_features"], run / "members", chosen, b["pred_graph"], mean, std, device)
    pred, spread = out.mean(axis=0), out[:, :, TC].std(axis=0)
    args.out.mkdir(parents=True, exist_ok=True)
    test_file = run / "share" / "test_predictions.npz"             # named by its hash, so a comparison uses this run's own
    test_sha = hashlib.sha256(test_file.read_bytes()).hexdigest() if test_file.is_file() else ""
    save = {"ids": b["pred_ids"], "pred": pred, "member_pred": out, "ln1p_tc_spread": spread, "target_names": np.array(TARGETS),
            "test_predictions_sha256": np.array(test_sha)}
    summary = {"bundle": str(args.bundle), "bundle_sha256": hashlib.sha256(args.bundle.read_bytes()).hexdigest(),
               "run": str(run), "ensemble": result["ensemble"], "rows": int(len(pred)), **S.device_info(torch, device)}
    if private:
        summary["private_rows"] = private
    tc_pred = np.clip(np.expm1(pred[:, TC]), 0.0, None)
    summary["predicted_tc_k_quartiles"] = [round(float(x), 3) for x in np.percentile(tc_pred, [25, 50, 75])]
    summary["predicted_at_least"] = {f"{t}k": int((tc_pred >= t).sum()) for t in (1, 5, 10, 20)}
    if "pred_targets" in b.files:
        true = b["pred_targets"].astype(np.float64)
        save["true"] = true
        tc_true = np.expm1(true[:, TC])
        summary["tc_mae_k"] = round(float(np.mean(np.abs(tc_pred - tc_true))), 3)
        summary["lambda_mae"] = round(float(np.mean(np.abs(pred[:, 0] - true[:, 0]))), 4)
        if "pred_split" in b.files and test_file.is_file() and state.get("settings", {}).get("profile") != "smoke":
            t = np.load(test_file, allow_pickle=False)                # the run's test rows, plus these rows in test systems
            extra = b["pred_split"] == "test"
            y = np.concatenate([np.expm1(t["true"][:, TC]), tc_true[extra]])
            s = np.concatenate([np.clip(np.expm1(t["pred"][:, TC]), 0.0, None), tc_pred[extra]])
            summary["test_with_these_rows"] = {"added_rows": int(extra.sum()),
                                               "auc_tc_at_least_10k": round(auc((y >= 10).astype(float), s), 4),
                                               "tc_mae_k": round(float(np.mean(np.abs(s - y))), 3),
                                               "test_alone_auc": result["test"]["auc_tc_at_least_10k"],
                                               "test_alone_mae_k": result["test"]["tc_mae_k"]}
    np.savez_compressed(args.out / "predictions.npz", **save)
    write_atomic(args.out / "summary.json", json.dumps(summary, indent=1) + "\n")
    shown = {"rows": len(pred), "private_rows": private, "written": str(args.out)} if private else summary
    print(json.dumps(shown, indent=1))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("--workers", type=int, default=3)
    ex.add_argument("--weak", choices=["include", "exclude"], default="include")
    ex.add_argument("--extra-records", type=Path, help="a folder of scripts/bridge_phonon_records.py; its train/ rows are "
                    f"added to the fit rows, in a separate private bundle ({PRIVATE_PREFIX}train.npz)")
    ec = sub.add_parser("export-check")
    ec.add_argument("records", type=Path, help="a folder of scripts/bridge_phonon_records.py")
    ec.add_argument("--workers", type=int, default=1)
    ew = sub.add_parser("export-weak")
    ew.add_argument("--workers", type=int, default=3)
    pr = sub.add_parser("predict")
    pr.add_argument("bundle", type=Path)
    pr.add_argument("--run", type=Path, required=True, help="a finished train --out folder (members/ and share/)")
    pr.add_argument("--train-bundle", type=Path, required=True, help="the bundle that run was trained on")
    pr.add_argument("--out", type=Path, required=True)
    pr.add_argument("--device", default="auto")
    tr = sub.add_parser("train")
    tr.add_argument("bundle", type=Path)
    tr.add_argument("--out", type=Path, required=True)
    tr.add_argument("--hours", type=float, default=6.0)
    tr.add_argument("--device", default="auto")
    tr.add_argument("--profile", choices=["full", "smoke"], default="full")
    tr.add_argument("--epochs", type=int, default=300)
    tr.add_argument("--patience", type=int, default=30)
    tr.add_argument("--seed", type=int, default=0)
    tr.add_argument("--expect-sha256", default="")
    args = parser.parse_args(argv)
    if args.command == "export":
        cmd_export(args.workers, args.weak, args.extra_records)
        return 0
    if args.command == "export-check":
        cmd_export_check(args.records, args.workers)
        return 0
    if args.command == "export-weak":
        cmd_export_weak(args.workers)
        return 0
    if args.command == "predict":
        return cmd_predict(args)
    keep_awake(True)
    try:
        return cmd_train(args)
    finally:
        keep_awake(False)


if __name__ == "__main__":
    raise SystemExit(main())
