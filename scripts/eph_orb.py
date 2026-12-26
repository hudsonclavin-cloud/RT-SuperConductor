#!/usr/bin/env python3
"""Does a pretrained force model's view of each atom help the electron-phonon network? Plan and rules: docs/eph-orb.md.

One change to the recorded network of scripts/eph_gpu.py: each atom also gets the 256 numbers that Orb-v3 (a force
model trained on millions of crystals, Apache-2.0) computes for it. They go through one linear layer, which starts at
zero, and are added to the atom's starting vector. eph_gpu.py and structure_gpu_train.py are used unchanged.

    python scripts/eph_orb.py features --weights orb-v3-direct-inf-mpa-20250404.ckpt    # in the cloud container
    python scripts/eph_orb.py export                                                    # same place, when that is done
    python scripts/eph_orb.py train --out runs/orb-rehearsal --profile smoke --device cuda              # 1-2 minutes
    python scripts/eph_orb.py train --out runs/orb-YYYYMMDD --device cuda                               # one night
    python scripts/eph_orb.py judge runs/orb-YYYYMMDD/share/predictions.npz                             # the rules again

The data file is data/processed/local-gpu/eph-orb.npz, a folder that git ignores.

features and export need the reduced Alexandria files (scripts/alexandria_eph_2025.py) and pymatgen, and features needs
orb-models. train and judge need numpy and PyTorch only: Orb is not needed on the computer that trains.

train makes the five recorded networks four times, always in pairs with the same settings and seed: without and with
Orb's numbers ("plain", "orb"), on the usual rows ("main") and with the best materials taken out of training ("top").
A locked band of chemical systems, taken out of the fit rows, is scored once, at the end. A stopped run goes on where it
was when the same command is given again. No candidate is scored here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import eph_gpu as E  # noqa: E402
import live_metrics as live  # noqa: E402

OUT = ROOT / "data/processed/local-gpu/eph-orb.npz"
CHUNKS = ROOT / "data/processed/local-gpu/eph-orb-chunks"
RECORDED = ROOT / "data/benchmarks/local-gpu/eph-20261128"
CHUNK = 100                                               # structures per saved piece of Orb's numbers
ORB_MODEL = "orb-v3-direct-inf-mpa-20250404"
ORB_WEIGHTS_SHA256 = "787f52b555ad42c34da00cbbeaa969e93ad2fe74dcda76d2c16b8ddf9b298602"
# The data file, set when it was made; train refuses any other.
BUNDLE_SHA256 = "0688eb60303afe3402ca1c40e5e5db758a665beefc42eeb51cfcdca0361842de"

# The five networks of the recorded ensemble (data/benchmarks/local-gpu/eph-20261128/members.json): number = seed.
MEMBERS = {
    29: {"conv": 5, "hidden": 256, "lr": 0.0005, "batch": 64, "dropout": 0.0, "weight_decay": 1e-05},
    1: {"conv": 6, "hidden": 192, "lr": 0.001, "batch": 256, "dropout": 0.1, "weight_decay": 1e-05},
    26: {"conv": 5, "hidden": 256, "lr": 0.0005, "batch": 64, "dropout": 0.0, "weight_decay": 1e-05},
    19: {"conv": 5, "hidden": 128, "lr": 0.0005, "batch": 128, "dropout": 0.1, "weight_decay": 0.0001},
    7: {"conv": 5, "hidden": 256, "lr": 0.0005, "batch": 64, "dropout": 0.0, "weight_decay": 1e-05},
}
ARMS = ("plain", "orb")
SETS = ("main", "top")

# The rules of docs/eph-orb.md, fixed before any network was trained. tests/test_eph_orb.py ties the two together.
LOCK_SALT, LOCK_SHARE = "eph-lock-2|", 0.15               # share of the fit band's chemical systems kept for scoring
TOP_SHARE = 0.05                                          # "top": the best 5% by calculated Tc are taken out of training
GATE_K = (1.88, 2.33)                                     # plain networks on the recorded test rows, or the run is void
NEEDED_RATIO = 0.90                                       # orb error / plain error, at most
NEEDED_PAIRS = 4                                          # of 5 pairs, orb the lower one
NEEDED_FOUND = 0.10                                       # more of the hidden best found, as a share
RESAMPLES = 10_000


def elements_of(composition: str) -> str:
    return ",".join(sorted(part.split(":")[0] for part in composition.split(";")))


def is_locked(composition: str) -> bool:
    """A whole element set of the fit band that is kept out of training here and scored once."""
    if E.split_of(composition) != "fit":
        return False
    digest = hashlib.sha256((LOCK_SALT + elements_of(composition)).encode()).hexdigest()
    return int(digest[:12], 16) / 16 ** 12 < LOCK_SHARE


def roles_of(compositions, split) -> np.ndarray:
    """fit, valid, test (as recorded) or lock."""
    return np.array(["lock" if s == "fit" and is_locked(str(c)) else str(s) for c, s in zip(compositions, split)])


# ---------------------------------------------------------------------------
# Orb's numbers in one byte each, so that the file is small enough to hand over

def pack(x: np.ndarray) -> dict:
    lo, hi = x.min(axis=0).astype(np.float64), x.max(axis=0).astype(np.float64)
    step = np.where(hi > lo, (hi - lo) / 254, 1.0)
    middle = (hi + lo) / 2
    return {"orb_q": np.round((x - middle) / step).astype(np.int8), "orb_step": step.astype(np.float32),
            "orb_middle": middle.astype(np.float32)}


def unpack(bundle) -> np.ndarray:
    return bundle["orb_q"].astype(np.float32) * bundle["orb_step"] + bundle["orb_middle"]


def scaled(x: np.ndarray, node_graph: np.ndarray, fit_graphs: np.ndarray) -> np.ndarray:
    """Each number standardised over the atoms of the fit rows only, and clipped at 10 spreads."""
    mine = np.isin(node_graph, fit_graphs)
    mean, sd = x[mine].mean(axis=0, dtype=np.float64), x[mine].std(axis=0, dtype=np.float64)
    return np.clip((x - mean) / np.where(sd > 1e-9, sd, 1.0), -10, 10).astype(np.float32)


# ---------------------------------------------------------------------------
# Export (needs pymatgen and orb-models)

def read_structures(wanted: set) -> dict:
    import gzip
    found = {}
    for path in sorted(E.EPH.glob("structures-*.jsonl.gz")):
        for line in gzip.open(path, "rt", encoding="utf-8"):
            d = json.loads(line)
            if d["mat_id"] in wanted:
                found[d["mat_id"]] = d["structure"]
    return found


def turns() -> list[np.ndarray]:
    """The 12 turns that bring a tetrahedron onto itself. Averaging over them removes what depends on a direction."""
    half = [np.diag(v) for v in ([1.0, 1.0, 1.0], [1.0, -1.0, -1.0], [-1.0, 1.0, -1.0], [-1.0, -1.0, 1.0])]
    swap = [np.eye(3), np.eye(3)[[1, 2, 0]], np.eye(3)[[2, 0, 1]]]
    return [c @ d for c in swap for d in half]


def orb_chunk(model, adapter, torch, structures: list, atoms_per_batch: int, rotations=None):
    """Atomic numbers, and Orb's 256 numbers for every atom averaged over the rotations, in the structures' atom order.

    Orb is not built to give the same numbers when a crystal is only turned (docs/eph-orb.md), so each crystal is
    shown to it in every rotation given and the numbers are averaged."""
    from pymatgen.io.ase import AseAtomsAdaptor
    atoms = [AseAtomsAdaptor.get_atoms(s) for s in structures]
    rotations = turns() if rotations is None else rotations
    device = next(model.parameters()).device
    out, start = [], 0
    while start < len(atoms):
        stop, n = start + 1, len(atoms[start])
        while stop < len(atoms) and n + len(atoms[stop]) <= atoms_per_batch:
            n += len(atoms[stop])
            stop += 1
        total = 0.0
        for rotation in rotations:
            turned = []
            for a in atoms[start:stop]:
                a = a.copy()
                a.set_cell(np.asarray(a.cell) @ rotation.T, scale_atoms=True)
                turned.append(a)
            graph = adapter.from_ase_atoms_list(turned)
            with torch.inference_mode(), torch.autocast(device.type, dtype=torch.bfloat16):
                total = total + model.model(graph)["node_features"].float().cpu().numpy().astype(np.float64)
        out.append((total / len(rotations)).astype(np.float32))
        start = stop
    return np.concatenate([a.numbers for a in atoms]), np.concatenate(out)


def chunks_of(ids: list) -> dict:
    return {CHUNKS / f"{start:06d}.npz": ids[start:start + CHUNK] for start in range(0, len(ids), CHUNK)}


def is_made(path: Path, ids: list) -> bool:
    return path.is_file() and [str(i) for i in np.load(path)["ids"]] == ids


def cmd_features(args) -> int:
    """Orb's numbers for every row of the recorded run, in pieces. Several of these can share the work (--part, --of)."""
    import torch
    from orb_models.forcefield import pretrained
    from pymatgen.core import Structure

    if hashlib.sha256(args.weights.read_bytes()).hexdigest() != ORB_WEIGHTS_SHA256:
        raise SystemExit(f"{args.weights} is not the {ORB_MODEL} file this was written for")
    mine = list(chunks_of(sorted(E.read_rows("exclude"))).items())[args.part::args.of]
    todo = [(path, ids) for path, ids in mine if not is_made(path, ids)]
    print(f"part {args.part} of {args.of}: {len(todo)} of {len(mine)} pieces to make", flush=True)
    torch.set_num_threads(args.threads)
    model, adapter = pretrained.orb_v3_direct_inf_mpa(weights_path=str(args.weights), device=args.device, compile=False)
    model.eval()
    structures = read_structures({i for _, ids in todo for i in ids})
    CHUNKS.mkdir(parents=True, exist_ok=True)
    for path, ids in todo:
        began = time.time()
        numbers, x = orb_chunk(model, adapter, torch, [Structure.from_dict(structures[i]) for i in ids], args.atoms)
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, ids=np.array(ids), numbers=numbers, x=x)
        os.replace(tmp, path)
        print(f"{path.stem}: {len(x)} atoms in {time.time() - began:.0f} s", flush=True)
    return 0


def cmd_export(args) -> int:
    """The recorded run's rows and graphs, with Orb's numbers, as the one file that the training computer needs."""
    from pymatgen.core import Element

    import structure_gpu as G

    table = np.load(E.WEAK_BUNDLE, allow_pickle=False)     # the recorded element table, committed with the weak rows
    symbols = [str(s) for s in table["elem_symbols"]]
    rows = E.read_rows("exclude")                          # the rows of the recorded run
    ids = sorted(rows)
    missing = [path.name for path, mine in chunks_of(ids).items() if not is_made(path, mine)]
    if missing:
        raise SystemExit(f"{len(missing)} pieces of Orb's numbers are missing, {missing[0]} first: run the features step")
    kept = E.graphs_for(rows, {s: i for i, s in enumerate(symbols)}, args.workers)
    if [i for i, _ in kept] != ids:
        raise SystemExit(f"{len(ids) - len(kept)} rows have no graph")
    bundle = G.stack_graphs([g for _, g in kept])
    parts = [np.load(path) for path in chunks_of(ids)]
    numbers, x = np.concatenate([p["numbers"] for p in parts]), np.concatenate([p["x"] for p in parts])
    own = np.array([Element(s).Z if Element.is_valid_symbol(s) else 0 for s in symbols])
    if not np.array_equal(own[bundle["node_species"][:, 0]], numbers):
        raise SystemExit("the atoms of the graphs and of Orb's numbers are not in the same order")
    if not np.isfinite(x).all():
        raise SystemExit("Orb gave a number that is not finite")
    packed = pack(x)
    sd = x.std(axis=0)
    worst = float(np.max(np.sqrt(np.mean((unpack(packed) - x) ** 2, axis=0)) / np.where(sd > 1e-9, sd, 1.0)))
    bundle.update({"elem_features": table["elem_features"], "elem_symbols": table["elem_symbols"],
                   "cutoff_angstrom": table["cutoff_angstrom"], "max_neighbors": table["max_neighbors"],
                   "eph_graph": np.arange(len(ids), dtype=np.int32), "eph_ids": np.array(ids),
                   "eph_composition": np.array([rows[i][0] for i in ids]),
                   "eph_targets": np.array([rows[i][1] for i in ids], np.float32),
                   "eph_split": np.array([E.split_of(rows[i][0]) for i in ids]),
                   "eph_target_names": np.array(E.TARGETS), "orb_model": np.array(ORB_MODEL), **packed})
    role = roles_of(bundle["eph_composition"], bundle["eph_split"])
    recorded = np.load(RECORDED / "test_predictions.npz", allow_pickle=False)
    test = bundle["eph_split"] == "test"
    same = (np.array_equal(bundle["eph_ids"][test], recorded["ids"])
            and np.allclose(bundle["eph_targets"][test], recorded["true"], atol=1e-5))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.out, **bundle)
    print(json.dumps({"rows": {r: int((role == r).sum()) for r in ("fit", "lock", "valid", "test")},
                      "locked systems": len({elements_of(str(c)) for c in bundle["eph_composition"][role == "lock"]}),
                      "atoms": int(len(x)), "test rows and targets are the recorded run's": bool(same),
                      "worst rounding error, as a share of a number's spread": round(worst, 4),
                      "bytes": args.out.stat().st_size, "sha256": hashlib.sha256(args.out.read_bytes()).hexdigest()}, indent=1))
    return 0 if same else 1


# ---------------------------------------------------------------------------
# The one change to the network

def orb_parts(torch, S, bundle, device):
    """The graph store and the encoder of structure_gpu_train.py, each with Orb's numbers added."""

    class OrbGraphs(S.Graphs):
        orb = None                                         # atoms x 256, set for each training set (its own scaling)

        def batch(self, gids):
            b = super().batch(gids)
            count = self.node_off[gids + 1] - self.node_off[gids]
            start = torch.cumsum(count, 0) - count
            local = torch.arange(len(b["node_graph"]), device=self.device) - start[b["node_graph"]]
            b["orb"] = self.orb[self.node_off[gids][b["node_graph"]] + local]
            return b

    class OrbEncoder(torch.nn.Module):
        def __init__(self, base, width: int, hidden: int):
            super().__init__()
            self.base, self.out_dim = base, base.out_dim
            self.orb = torch.nn.Parameter(torch.zeros(width, hidden))   # zero: both arms start as the same network

        def forward(self, b):
            handle = self.base.inp.register_forward_hook(lambda module, given, h: h + b["orb"] @ self.orb)
            try:
                return self.base(b)
            finally:
                handle.remove()

    def build_encoder(torch_, elem_features, ns):
        return OrbEncoder(S.build_encoder(torch_, elem_features, ns), bundle["orb_q"].shape[1], ns.hidden)

    return OrbGraphs(torch, bundle, device), SimpleNamespace(build_encoder=build_encoder)


# ---------------------------------------------------------------------------
# The rules

def kelvin(member_pred: np.ndarray) -> np.ndarray:
    """members x rows x targets -> the ensemble's Tc, as eph_gpu.py computes it."""
    return np.clip(np.expm1(member_pred.mean(axis=0)[:, E.TC]), 0.0, None)


def found_share(hidden: np.ndarray, score: np.ndarray) -> float:
    """Of the K highest-ranked rows, the share that is hidden ones, K being the number of hidden rows."""
    k = int(hidden.sum())
    return float(hidden[np.argsort(-score, kind="stable")[:k]].mean()) if k else float("nan")


def judge(p, resamples: int = RESAMPLES, seed: int = 0, scored: str = "lock", gate: str = "test") -> dict:
    """The verdict of docs/eph-orb.md from the saved predictions: the first line of its table that fits."""
    tc = np.expm1(p["true"][:, E.TC].astype(np.float64))
    mine, gate_rows = p["role"] == scored, p["role"] == gate
    pool = mine | gate_rows                                 # the finding test uses both: no network here trained on either
    pred = {(s, a): kelvin(p[f"{s}_{a}"].astype(np.float64)) for s in SETS for a in ARMS}
    err = {a: np.abs(pred["main", a] - tc) for a in ARMS}
    gate_k = float(err["plain"][gate_rows].mean())
    single = np.stack([p[f"main_{a}"][:, mine, E.TC] for a in ARMS]).astype(np.float64)
    own = np.abs(np.clip(np.expm1(single), 0, None) - tc[mine]).mean(axis=2)      # arms x members: each network's own error
    pairs = int((own[1] < own[0]).sum())
    h, sp, so = (tc >= float(p["top_from_k"]))[pool], pred["top", "plain"][pool], pred["top", "orb"][pool]

    rng = np.random.default_rng(seed)                       # whole chemical systems are drawn, as in docs/eph-surrogate.md
    systems, which = np.unique(p["system"][mine], return_inverse=True)
    n = len(systems)
    sums = {a: np.bincount(which, weights=err[a][mine], minlength=n) for a in ARMS}
    names, where = np.unique(p["system"][pool], return_inverse=True)
    rows_of = np.split(np.argsort(where, kind="stable"), np.cumsum(np.bincount(where))[:-1])
    ratios, gains = np.empty(resamples), np.empty(resamples)
    for r in range(resamples):
        drawn = rng.integers(0, n, n)
        ratios[r] = sums["orb"][drawn].sum() / sums["plain"][drawn].sum()
        rows = np.concatenate([rows_of[k] for k in rng.integers(0, len(names), len(names))])
        gains[r] = found_share(h[rows], so[rows]) - found_share(h[rows], sp[rows])
    q = float(err["orb"][mine].sum() / err["plain"][mine].sum())
    q_lo, q_hi = (float(v) for v in np.nanpercentile(ratios, [2.5, 97.5]))
    found = {a: found_share(h, s) for a, s in (("plain", sp), ("orb", so))}
    gain = found["orb"] - found["plain"]
    g_lo, g_hi = (float(v) for v in np.nanpercentile(gains, [2.5, 97.5]))
    lower = q <= NEEDED_RATIO and q_hi < 1 and pairs >= NEEDED_PAIRS
    spots = gain >= NEEDED_FOUND and g_lo > 0
    if not GATE_K[0] <= gate_k <= GATE_K[1]:
        verdict = "VOID"
    elif (lower and g_hi < 0) or (spots and q_lo > 1):
        verdict = "SPLIT"
    elif lower:
        verdict = "ADOPT"
    elif spots:
        verdict = "SPOTS"
    elif q_hi < 1:
        verdict = "SMALL"
    else:
        verdict = "NO GAIN"
    top = float(p["top_from_k"])
    hydrogen = mine & np.array(["H" in s.split(",") for s in p["system"]])
    lam = p["true"][mine, 0]

    def both(f):
        return {a: round(float(v), 4) if np.isfinite(v) else None for a, v in ((a, f(a)) for a in ARMS)}

    def share(rows):
        return both(lambda a: (pred["top", a][pool][rows] >= top).mean() if rows.any() else float("nan"))

    return {"verdict": verdict, "scored_rows": int(mine.sum()), "scored_systems": int(n),
            "gate_plain_tc_mae_k": round(gate_k, 3), "gate_needs_k": list(GATE_K),
            "tc_mae_k": both(lambda a: err[a][mine].mean()),
            "error_ratio": round(q, 4), "error_ratio_95": [round(q_lo, 4), round(q_hi, 4)], "pairs_orb_lower": pairs,
            "hidden_from_k": round(top, 2), "hidden_rows": int(h.sum()), "hidden_among": int(pool.sum()),
            "hidden_found": both(found.get),
            "found_gain": round(gain, 4), "found_gain_95": [round(g_lo, 4), round(g_hi, 4)],
            "reported_only": {
                "hidden_predicted_at_or_above_the_line": share(h),
                "others_predicted_at_or_above_the_line": share(~h),
                "lambda_mae": both(lambda a: np.abs(p[f"main_{a}"][:, mine, 0].mean(axis=0) - lam).mean()),
                "tc_mae_k_with_hydrogen": both(lambda a: err[a][hydrogen].mean() if hydrogen.any() else float("nan")),
                "auc_tc_at_least_10k": both(lambda a: E.auc((tc[mine] >= 10).astype(float), pred["main", a][mine]))}}


# ---------------------------------------------------------------------------
# Training (numpy and PyTorch only; runs on the owner's GPU)

def cmd_train(args) -> int:
    import torch

    import structure_gpu_train as S

    live.start(args.out)
    device = S.pick_device(torch, args.device)
    share = args.out / "share"
    if (share / "result.json").is_file():
        raise SystemExit(f"{args.out} is finished (share/result.json exists): the locked rows are scored once")
    if not args.bundle.is_file():
        raise SystemExit(f"the data file {args.bundle} is not there: put eph-orb.npz in that folder first")
    sha = hashlib.sha256(args.bundle.read_bytes()).hexdigest()
    if args.expect_sha256 and sha != args.expect_sha256.strip().lower():
        raise SystemExit(f"{args.bundle} is not the file this run was planned for (sha256 {sha})")
    b = np.load(args.bundle, allow_pickle=False)
    smoke = args.profile == "smoke"
    role = roles_of(b["eph_composition"], b["eph_split"])
    raw = b["eph_targets"].astype(np.float64)
    tc = np.expm1(raw[:, E.TC])
    top_from_k = float(np.quantile(tc[(role == "fit") | (role == "valid")], 1 - TOP_SHARE))
    fit, valid = np.flatnonzero(role == "fit"), np.flatnonzero(role == "valid")
    scored = np.flatnonzero((role == "lock") | (role == "test"))
    if smoke:                                               # a rehearsal never touches the locked or the test rows
        fit, valid = fit[:400], valid[:100]
        scored = valid
    rows = {"main": (fit, valid), "top": (fit[tc[fit] < top_from_k], valid[tc[valid] < top_from_k])}
    members = {19: MEMBERS[19]} if smoke else MEMBERS        # smoke: the smallest network only
    max_epochs, patience = (2, 1) if smoke else (args.epochs, args.patience)

    share.mkdir(parents=True, exist_ok=True)

    def say(message: str) -> None:
        S.log(message)
        with open(share / "log.txt", "a", encoding="utf-8") as handle:
            handle.write(time.strftime("%Y-%m-%d %H:%M:%S ") + message + "\n")

    settings = {"profile": args.profile, "bundle_sha256": sha, "epochs": args.epochs, "patience": args.patience}
    state_path = args.out / "state.json"
    state = json.loads(state_path.read_text()) if state_path.is_file() else {"spent_s": 0.0, "settings": settings}
    if state["settings"] != settings:
        raise SystemExit(f"{args.out} was started with {state['settings']}, not {settings}: use a new --out")
    E.write_atomic(state_path, json.dumps(state) + "\n")     # now, so that a rerun can never go on with another data file
    clock = E.Clock(state["spent_s"], state["spent_s"] + args.hours * 3600.0, say)

    elem = b["elem_features"]
    graphs, with_orb = orb_parts(torch, S, b, device)
    numbers = unpack(b)
    node_graph = np.repeat(np.arange(len(b["graph_sites"])), np.diff(b["node_offsets"]))
    gid = b["eph_graph"].astype(np.int64)
    build = {"plain": S, "orb": with_orb}
    jobs = [(s, a, i) for s in SETS for i in members for a in ARMS]           # pairs side by side; the main set first
    paths = {j: args.out / "members" / j[0] / j[1] / f"{j[2]:03d}.pt" for j in jobs}
    say(f"device {device}; " + "; ".join(f"{s}: {len(rows[s][0])} fit, {len(rows[s][1])} validation rows" for s in SETS)
        + f"; {sum(p.with_suffix('.json').is_file() for p in paths.values())} of {len(jobs)} networks already made")

    scaling = {}
    for s in SETS:
        f, v = rows[s]
        mean, std = raw[f].mean(axis=0), raw[f].std(axis=0)
        scaling[s] = (mean, std)
        graphs.orb = torch.as_tensor(scaled(numbers, node_graph, gid[f]), device=device)
        data = {"G": torch.as_tensor(gid, device=device),
                "Y": torch.as_tensor(((raw - mean) / std).astype(np.float32), device=device),
                "fit": f, "valid_t": torch.as_tensor(v, device=device)}
        for job in (j for j in jobs if j[0] == s):
            _, arm, i = job
            path = paths[job]
            if path.is_file() and path.with_suffix(".json").is_file():
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            clock.tick()
            before = clock.spent
            result, _ = E.train_member(torch, build[arm], graphs, elem, members[i], i, data, max_epochs, patience, clock,
                                       device, label=f"{s} {arm} network {i}")
            if clock.left() < 300:                          # cut short by --hours: not a finished network
                say(f"the {args.hours} h are used; give the same command again to go on ({s} {arm} network {i} is next)")
                return 3
            if result["best_state"] is None:
                raise SystemExit(f"{s} {arm} network {i} never gave a finite validation error; nothing was scored")
            tmp = path.with_suffix(".tmp")
            torch.save(result.pop("best_state"), tmp)
            os.replace(tmp, path)
            clock.tick()
            record = {"set": s, "arm": arm, "index": i, "config": members[i], **result,
                      "minutes": round((clock.spent - before) / 60, 2)}
            E.write_atomic(path.with_suffix(".json"), json.dumps(record) + "\n")
            state["spent_s"] = clock.spent
            E.write_atomic(state_path, json.dumps(state) + "\n")
            left = sum(not p.with_suffix(".json").is_file() for p in paths.values())
            say(f"{s} {arm} network {i}: validation MSE {result['valid_mse']:.4f}, Tc column {result['valid_mse_tc']:.4f}, "
                f"{record['minutes']} min; {left} networks to go")

    records = {j: json.loads(p.with_suffix(".json").read_text()) for j, p in paths.items()}
    save = {"ids": b["eph_ids"][scored], "true": raw[scored], "role": role[scored], "members": np.array(list(members)),
            "system": np.array([elements_of(str(c)) for c in b["eph_composition"][scored]]),
            "top_from_k": np.array(top_from_k), "target_names": np.array(E.TARGETS)}
    for step in ("check", "score"):                         # every network is checked before any locked row is touched
        for s in SETS:
            f, v = rows[s]
            mean, std = scaling[s]
            graphs.orb = torch.as_tensor(scaled(numbers, node_graph, gid[f]), device=device)
            for arm in ARMS:
                chosen = [{"index": i, "config": c} for i, c in members.items()]
                out = E.member_outputs(torch, build[arm], graphs, elem, args.out / "members" / s / arm, chosen,
                                       gid[v if step == "check" else scored], mean, std, device)
                if step == "score":
                    save[f"{s}_{arm}"] = out.astype(np.float32)
                    continue
                again = (((out - raw[v]) / std) ** 2).mean(axis=(1, 2))
                for i, value in zip(members, again):
                    if not abs(value - records[s, arm, i]["valid_mse"]) < 2e-3:
                        raise SystemExit(f"{s} {arm} network {i} does not repeat its validation error ({value:.5f}, "
                                         f"recorded {records[s, arm, i]['valid_mse']}); nothing was scored")
    if not all(np.isfinite(save[f"{s}_{a}"]).all() for s in SETS for a in ARMS):
        raise SystemExit("a network gave a number that is not finite; nothing was judged")
    np.savez_compressed(share / "predictions.npz", **save)
    E.write_atomic(share / "members.json", json.dumps(list(records.values()), indent=1) + "\n")
    verdict = judge(save, resamples=200, scored="valid", gate="valid") if smoke else judge(save)
    if smoke:
        verdict = {"verdict": "REHEARSAL: the numbers below mean nothing", "numbers": verdict}
    result = {"plan": "docs/eph-orb.md", "bundle_sha256": sha, "profile": args.profile, **S.device_info(torch, device),
              "rows": {f"{s} {k}": int(len(r)) for s in SETS for k, r in zip(("fit", "valid"), rows[s])},
              "hours_spent": round(state["spent_s"] / 3600, 2), **verdict}
    E.write_atomic(share / "result.json", json.dumps(result, indent=1) + "\n")
    say(json.dumps(verdict))
    return 0


def cmd_judge(args) -> int:
    print(json.dumps(judge(np.load(args.predictions, allow_pickle=False)), indent=1))
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    fe = sub.add_parser("features")
    fe.add_argument("--weights", type=Path, required=True)
    fe.add_argument("--part", type=int, default=0)
    fe.add_argument("--of", type=int, default=1)
    fe.add_argument("--threads", type=int, default=1)
    fe.add_argument("--device", default="cpu")
    fe.add_argument("--atoms", type=int, default=128, help="atoms per batch")
    ex = sub.add_parser("export")
    ex.add_argument("--out", type=Path, default=OUT)
    ex.add_argument("--workers", type=int, default=3)
    tr = sub.add_parser("train")
    tr.add_argument("bundle", type=Path, nargs="?", default=OUT)
    tr.add_argument("--out", type=Path, required=True)
    tr.add_argument("--hours", type=float, default=12.0, help="stop after this long; the same command goes on later")
    tr.add_argument("--device", default="auto")
    tr.add_argument("--profile", choices=["full", "smoke"], default="full")
    tr.add_argument("--epochs", type=int, default=300)
    tr.add_argument("--patience", type=int, default=30)
    tr.add_argument("--expect-sha256", default=BUNDLE_SHA256)
    ju = sub.add_parser("judge")
    ju.add_argument("predictions", type=Path)
    args = parser.parse_args(argv)
    if args.command == "features":
        return cmd_features(args)
    if args.command == "export":
        return cmd_export(args)
    if args.command == "judge":
        return cmd_judge(args)
    E.keep_awake(True)
    try:
        return cmd_train(args)
    finally:
        E.keep_awake(False)


if __name__ == "__main__":
    raise SystemExit(main())
