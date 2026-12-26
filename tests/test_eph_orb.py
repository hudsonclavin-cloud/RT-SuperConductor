"""scripts/eph_orb.py: the only change is Orb's numbers, the locked rows stay out of training, and the rules are the plan's."""
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import eph_gpu as E  # noqa: E402
import eph_orb as O  # noqa: E402

SYMBOLS = ["H", "B", "C", "N", "Mg", "Al", "Si", "Ca", "Ti", "V", "Fe", "Ga", "Y", "Zr", "Nb", "Mo", "Sn", "La", "Ta", "W"]


def world(n=1100, seed=0, width=6):
    """A made-up bundle: random small graphs over real element pairs, with Orb's numbers random."""
    rng = np.random.default_rng(seed)
    pairs = list(itertools.combinations(range(len(SYMBOLS)), 2))
    sites = rng.integers(2, 6, n)
    node_off = np.concatenate([[0], np.cumsum(sites)])
    species, src, dst, dist, compositions = [], [], [], [], []
    for k in range(n):
        a, b = pairs[rng.integers(len(pairs))]
        mine = np.array([a, b] + list(rng.choice([a, b], sites[k] - 2)))
        species.append(np.stack([mine, *[np.zeros(len(mine), int)] * 3], 1))
        for i in range(sites[k]):
            src += [i] * 4
            dst += list(rng.integers(0, sites[k], 4))
            dist += list(rng.uniform(1.5, 6, 4))
        share = (mine == a).mean()
        compositions.append(f"{SYMBOLS[a]}:{share:.3f};{SYMBOLS[b]}:{1 - share:.3f}")
    occ = np.zeros((node_off[-1], 4), np.float16)
    occ[:, 0] = 1
    lam = rng.uniform(0.2, 2.0, n)
    wlog = rng.uniform(100, 600, n)
    tc = np.clip((lam - 0.2) * wlog / 25, 0, None)
    return {"node_offsets": node_off.astype(np.int64), "edge_offsets": (node_off * 4).astype(np.int64),
            "node_species": np.concatenate(species).astype(np.int16), "node_occ": occ,
            "edge_src": np.array(src, np.int16), "edge_dst": np.array(dst, np.int16), "edge_dist": np.array(dist, np.float16),
            "graph_volume_per_atom": rng.uniform(8, 30, n).astype(np.float32), "graph_sites": sites.astype(np.int16),
            "elem_features": rng.normal(size=(len(SYMBOLS), 5)).astype(np.float32), "elem_symbols": np.array(SYMBOLS),
            "eph_graph": np.arange(n, dtype=np.int32), "eph_ids": np.array([f"agm{k:09d}" for k in range(n)]),
            "eph_composition": np.array(compositions),
            "eph_targets": np.stack([lam, np.log(wlog), np.log1p(tc)], 1).astype(np.float32),
            "eph_split": np.array([E.split_of(c) for c in compositions]), "eph_target_names": np.array(E.TARGETS),
            **O.pack(rng.normal(size=(node_off[-1], width)).astype(np.float32))}


# --- the rows ------------------------------------------------------------------------------------------------------

def test_a_locked_row_is_a_whole_element_set_of_the_fit_band():
    pairs = [f"{a}:0.5;{b}:0.5" for a, b in itertools.combinations(SYMBOLS, 2)]
    locked = [c for c in pairs if O.is_locked(c)]
    fit = [c for c in pairs if E.split_of(c) == "fit"]
    assert set(locked) < set(fit) and 0.05 < len(locked) / len(fit) < 0.30
    for c in pairs:                                          # another ratio, or another order, of the same elements
        a, b = (part.split(":")[0] for part in c.split(";"))
        assert O.is_locked(c) == O.is_locked(f"{b}:0.250;{a}:0.750")
    role = O.roles_of(pairs, [E.split_of(c) for c in pairs])
    assert set(role) == {"fit", "lock", "valid", "test"} and (role == "lock").sum() == len(locked)


def test_the_five_networks_are_the_recorded_ensemble():
    run = ROOT / "data/benchmarks/local-gpu/eph-20261128"
    recorded = {m["index"]: m["config"] for m in json.loads((run / "members.json").read_text())}
    assert list(O.MEMBERS) == json.loads((run / "result.json").read_text())["ensemble"]
    assert all(recorded[i] == c for i, c in O.MEMBERS.items())


# --- Orb's numbers -------------------------------------------------------------------------------------------------

def test_one_byte_per_number_loses_little_and_copes_with_a_constant():
    x = np.random.default_rng(0).normal(3, 7, (5000, 4)).astype(np.float32)
    x[:, 2] = 1.25
    back = O.unpack(O.pack(x))
    assert np.allclose(back[:, 2], 1.25)
    for k in (0, 1, 3):
        assert np.abs(back[:, k] - x[:, k]).max() <= 0.51 * (np.ptp(x[:, k]) / 254) + 1e-5


def test_scaling_uses_the_fit_atoms_only():
    x = np.concatenate([np.random.default_rng(1).normal(5, 2, (50, 3)), np.full((10, 3), 1e6)]).astype(np.float32)
    graph = np.repeat(np.arange(6), 10)
    y = O.scaled(x, graph, np.arange(5))
    assert np.allclose(y[:50].mean(axis=0), 0, atol=1e-4) and np.allclose(y[:50].std(axis=0), 1, atol=1e-3)
    assert (y[50:] == 10).all()                              # clipped, and it did not move the scale


def test_the_twelve_turns_cancel_whatever_points_somewhere():
    turns = O.turns()
    assert len(turns) == 12 and len({tuple(np.round(r, 6).ravel()) for r in turns}) == 12
    rng = np.random.default_rng(0)
    for r in turns:
        assert np.allclose(r @ r.T, np.eye(3)) and np.linalg.det(r) == pytest.approx(1)      # turns, not mirror images
    arrow, m = rng.normal(size=3), rng.normal(size=(3, 3))
    stretch = m + m.T - np.eye(3) * 2 * np.trace(m) / 3                                      # like a force and a stress
    assert np.allclose(np.mean([r @ arrow for r in turns], axis=0), 0)
    assert np.allclose(np.mean([r @ stretch @ r.T for r in turns], axis=0), 0)
    assert not np.allclose(np.mean([r @ stretch @ r.T for r in turns[:4]], axis=0), 0)       # the half turns alone would not


def test_the_average_keeps_the_atom_order_and_does_not_depend_on_how_the_crystal_lies():
    torch = pytest.importorskip("torch")
    pytest.importorskip("ase")
    core = pytest.importorskip("pymatgen.core")

    class Fake(torch.nn.Module):                             # numbers that point along x, one squared, one that does not turn
        def __init__(self):
            super().__init__()
            self.one = torch.nn.Parameter(torch.zeros(1))
            self.model = lambda graph: {"node_features": torch.tensor(np.concatenate(
                [np.stack([a.positions[:, 0], a.positions[:, 0] ** 2, a.numbers], 1) for a in graph]))}

    adapter = type("Adapter", (), {"from_ase_atoms_list": staticmethod(lambda atoms: atoms)})
    cell = core.Lattice([[3.1, 0.2, 0], [0, 4.0, 0.3], [0.5, 0, 5.2]])
    crystals = [core.Structure(cell, ["Nb", "Sn", "H"], [[0.1, 0.2, 0.3], [0.5, 0.6, 0.1], [0.7, 0.1, 0.9]]),
                core.Structure(cell, ["Mg", "B"], [[0, 0, 0.1], [0.4, 0.5, 0.6]])]
    c, s = np.cos(0.7), np.sin(0.7)
    spin = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    turned = [core.Structure(core.Lattice(x.lattice.matrix @ spin.T), x.species, x.frac_coords) for x in crystals]
    for per_batch in (1, 100):
        numbers, x = O.orb_chunk(Fake(), adapter, torch, crystals, per_batch)
        _, y = O.orb_chunk(Fake(), adapter, torch, turned, per_batch)
        assert numbers.tolist() == [41, 50, 1, 12, 5] and x[:, 2].tolist() == [41, 50, 1, 12, 5]
        assert np.allclose(x, y, atol=1e-4) and np.allclose(x[:, 0], 0, atol=1e-5)
        far = np.concatenate([(z.cart_coords ** 2).sum(axis=1) / 3 for z in crystals])
        assert np.allclose(x[:, 1], far, atol=1e-4)


def test_each_atom_gets_its_own_numbers():
    torch = pytest.importorskip("torch")
    import structure_gpu_train as S
    b = world(40)
    graphs, _ = O.orb_parts(torch, S, b, torch.device("cpu"))
    graphs.orb = torch.arange(b["node_offsets"][-1]).float().unsqueeze(1)      # every atom's number is its own place
    gids = torch.tensor([7, 3, 3, 39, 0])
    batch = graphs.batch(gids)
    want = np.concatenate([np.arange(b["node_offsets"][g], b["node_offsets"][g + 1]) for g in gids.tolist()])
    assert np.array_equal(batch["orb"].squeeze(1).numpy(), want)
    assert np.array_equal(batch["species"].numpy(), b["node_species"][want])


def trained(b, arm, orb, epochs=3, config=None):
    import torch

    import structure_gpu_train as S
    cpu = torch.device("cpu")
    graphs, with_orb = O.orb_parts(torch, S, b, cpu)
    graphs.orb = torch.as_tensor(orb)
    raw = b["eph_targets"].astype(np.float64)
    data = {"G": torch.arange(len(raw)), "Y": torch.as_tensor(((raw - raw.mean(0)) / raw.std(0)).astype(np.float32)),
            "fit": np.arange(100), "valid_t": torch.arange(100, 140)}
    result, _ = E.train_member(torch, S if arm == "plain" else with_orb, graphs, b["elem_features"], config or O.MEMBERS[19], 19,
                               data, epochs, 30, E.Clock(0, 1e9), cpu)
    return result


def test_with_orbs_numbers_at_zero_nothing_else_differs():
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)
    b = world(140)
    zero = np.zeros((b["node_offsets"][-1], 6), np.float32)
    plain, blank = trained(b, "plain", zero), trained(b, "orb", zero)
    assert plain["valid_mse"] == blank["valid_mse"] and plain["best_epoch"] == blank["best_epoch"]
    for key, value in plain["best_state"]["encoder"].items():
        assert torch.equal(value, blank["best_state"]["encoder"]["base." + key]), key
    for key, value in plain["best_state"]["head"].items():
        assert torch.equal(value, blank["best_state"]["head"][key]), key
    used = trained(b, "orb", O.scaled(O.unpack(b), np.zeros(len(zero), int), np.zeros(1, int)))
    assert used["valid_mse"] != plain["valid_mse"]           # and real numbers do reach the network
    assert used["best_state"]["encoder"]["orb"].abs().max() > 0


def test_both_networks_start_the_same_even_with_real_numbers():
    torch = pytest.importorskip("torch")
    from types import SimpleNamespace

    import structure_gpu_train as S
    b = world(40)
    graphs, with_orb = O.orb_parts(torch, S, b, torch.device("cpu"))
    graphs.orb = torch.as_tensor(O.scaled(O.unpack(b), np.zeros(b["node_offsets"][-1], int), np.zeros(1, int)))
    assert graphs.orb.abs().max() > 1
    out = []
    for build in (S, with_orb):
        torch.manual_seed(19)
        encoder = build.build_encoder(torch, b["elem_features"], SimpleNamespace(conv=2, hidden=32, embed=64, rbf=41, cutoff=8.0))
        encoder.eval()
        with torch.no_grad():
            out.append((encoder(graphs.batch(torch.arange(40))), torch.rand(3)))     # the same draws are left for what follows
    assert torch.equal(out[0][0], out[1][0]) and torch.equal(out[0][1], out[1][1])


def test_a_target_that_only_orb_knows_is_learnt_with_orb_and_not_without():
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)
    b = world(140)
    graph = np.repeat(np.arange(140), b["graph_sites"])
    secret = np.random.default_rng(5).normal(size=140).astype(np.float32)
    b["eph_targets"] = np.stack([secret, secret, secret], 1)
    orb = np.zeros((len(graph), 6), np.float32)
    orb[:, 3] = secret[graph]
    quick = {"conv": 2, "hidden": 32, "lr": 0.005, "batch": 16, "dropout": 0.0, "weight_decay": 1e-05}
    plain, used = (trained(b, arm, orb, epochs=30, config=quick) for arm in ("plain", "orb"))
    assert used["valid_mse"] < 0.5 * plain["valid_mse"]


# --- the rules -----------------------------------------------------------------------------------------------------

def predictions(orb=1.0, find=(0.3, 0.3), gate=2.1, seed=0, members_worse=0):
    """Made-up predictions with a chosen error ratio, share of the hidden best found, and gate value."""
    rng = np.random.default_rng(seed)
    n, m = 1200, 400
    tc = np.concatenate([rng.uniform(0, 20, n - 80), rng.uniform(30, 60, 80), rng.uniform(5, 20, m)])
    role = np.array(["lock"] * n + ["test"] * m)
    system = np.array([f"A{k % 500},B" for k in range(n)] + [f"T{k}" for k in range(m)])
    sign = rng.choice([-1, 1], n + m)
    size = rng.uniform(0.5, 1.5, n + m)
    ln = lambda k: np.log1p(np.clip(k, 0, None))             # noqa: E731
    out = {"role": role, "system": system, "top_from_k": np.array(25.0),
           "true": np.stack([tc / 30, np.full(n + m, 5.0), ln(tc)], 1)}
    size[n:] *= gate / size[n:].mean()
    for arm, factor in (("plain", 1.0), ("orb", orb)):
        one = np.stack([tc / 30, np.full(n + m, 5.0), ln(tc + sign * size * np.where(role == "lock", factor * 2, 1.0))], 1)
        out[f"main_{arm}"] = np.repeat(one[None], 5, 0)
    if members_worse:                                        # some single networks worse, the average unchanged
        shift = np.zeros(5)
        shift[:members_worse] = 0.6
        shift[members_worse:] = -0.6 * members_worse / (5 - members_worse)
        out["main_orb"][:, :, 2] += shift[:, None]
    for arm, share in zip(("plain", "orb"), find):
        score = np.minimum(tc, 20.0) * 0.5
        hidden = np.flatnonzero(tc > 25)
        score[hidden[: int(share * len(hidden))]] = 24.0
        score[hidden[int(share * len(hidden)):]] = 0.0
        out[f"top_{arm}"] = np.repeat(np.stack([tc / 30, np.full(n + m, 5.0), ln(score)], 1)[None], 5, 0)
    return out


@pytest.mark.parametrize("made, verdict", [
    (dict(orb=0.80), "ADOPT"),
    (dict(orb=0.80, find=(0.3, 0.6)), "ADOPT"),
    (dict(orb=0.80, find=(0.6, 0.3)), "SPLIT"),
    (dict(orb=1.20, find=(0.3, 0.6)), "SPLIT"),
    (dict(orb=1.00, find=(0.3, 0.6)), "SPOTS"),
    (dict(orb=0.95, find=(0.3, 0.6)), "SPOTS"),
    (dict(orb=0.95), "SMALL"),
    (dict(orb=0.80, members_worse=2), "SMALL"),
    (dict(orb=1.00), "NO GAIN"),
    (dict(orb=1.20), "NO GAIN"),
    (dict(orb=1.00, find=(0.30, 0.38)), "NO GAIN"),
    (dict(orb=0.80, gate=2.4), "VOID"),
    (dict(orb=0.80, gate=1.8), "VOID"),
])
def test_the_verdict_is_the_first_line_that_fits(made, verdict):
    got = O.judge(predictions(**made), resamples=300)
    assert got["verdict"] == verdict, got
    assert got["tc_mae_k"]["orb"] / got["tc_mae_k"]["plain"] == pytest.approx(got["error_ratio"], abs=2e-3)


def test_a_gain_that_rests_on_one_chemical_system_does_not_pass():
    p = predictions(orb=1.0)
    p["system"][:1200] = np.array([f"S{k}" for k in range(1200)])
    p["system"][:300] = "S0"
    better = p["main_plain"].copy()
    truth = p["true"][:, 2]
    better[:, :300, 2] = truth[:300]                         # a quarter of the rows perfect, all of one element set
    p["main_orb"] = better
    got = O.judge(p, resamples=300)
    assert got["error_ratio"] <= 0.90 and got["verdict"] == "NO GAIN"


def test_the_finding_test_counts_both_bands_and_the_error_test_only_the_locked_one():
    p = predictions(orb=0.80, find=(0.3, 0.6))
    extra = np.flatnonzero(p["role"] == "test")[:40]
    p["true"][extra, 2] = np.log1p(40.0)                     # forty hidden rows in the recorded test band, found by orb only
    for arm, k in (("plain", 0.0), ("orb", 24.0)):
        p[f"top_{arm}"][:, extra, 2] = np.log1p(k)
    for arm in O.ARMS:                                       # and predicted well, so that the gate is not disturbed
        p[f"main_{arm}"][:, extra, 2] = np.log1p(40.0 - 2.1)
    before, got = O.judge(predictions(orb=0.80, find=(0.3, 0.6)), 100), O.judge(p, 100)
    assert (before["hidden_rows"], got["hidden_rows"], got["hidden_among"], got["scored_rows"]) == (80, 120, 1600, 1200)
    assert got["error_ratio"] == before["error_ratio"] and got["found_gain"] > before["found_gain"]


def test_a_find_that_rests_on_one_chemical_system_or_on_two_rows_does_not_pass():
    p = predictions(find=(0.3, 0.3))
    hidden = np.flatnonzero(p["true"][:, 2] > np.log1p(25))
    one = hidden[:40]                                        # half of the hidden rows are one element set
    p["system"][one] = "ONE"
    for arm, k in (("plain", 0.0), ("orb", 24.0)):
        p[f"top_{arm}"][:, one, 2] = np.log1p(k)
    got = O.judge(p, resamples=300)
    assert got["found_gain"] >= 0.10 and got["found_gain_95"][0] <= 0 and got["verdict"] == "NO GAIN"
    p = predictions(find=(0.0, 0.0))
    few = np.argsort(-p["true"][:, 2])[:10]                  # ten hidden rows, two more of them found with orb
    p["top_from_k"] = np.expm1(p["true"][few[-1], 2])
    p["system"][few] = [f"F{k}" for k in range(10)]
    for arm, k in (("plain", 3), ("orb", 5)):
        p[f"top_{arm}"][:, few[:k], 2] = np.log1p(24.0)
    got = O.judge(p, resamples=300)
    assert got["hidden_rows"] == 10 and got["found_gain"] == pytest.approx(0.2) and got["verdict"] == "NO GAIN"


def test_a_little_worse_within_the_noise_is_not_a_split():
    got = O.judge(predictions(orb=0.80, find=(0.33, 0.30)), resamples=300)
    assert got["found_gain"] < 0 <= got["found_gain_95"][1] and got["verdict"] == "ADOPT"
    p = predictions(orb=1.0, find=(0.3, 0.6))
    ln, true = p["main_orb"][:, :1200, 2], np.expm1(p["true"][:1200, 2])
    shake = np.random.default_rng(3).uniform(0, 2.04, 1200)
    p["main_orb"][:, :1200, 2] = np.log1p(np.clip(true + (np.expm1(ln) - true) * shake, 0, None))
    got = O.judge(p, resamples=300)
    assert got["error_ratio"] > 1 > got["error_ratio_95"][0] and got["verdict"] == "SPOTS"


def test_the_gate_reads_the_plain_networks():
    p = predictions(orb=0.80)
    p["main_orb"][:, 1200:, 2] += 1.0                        # orb far off on the recorded test rows
    got = O.judge(p, resamples=100)
    assert got["verdict"] == "ADOPT" and O.GATE_K[0] < got["gate_plain_tc_mae_k"] < O.GATE_K[1]


def test_found_share_counts_the_hidden_among_the_top_k():
    hidden = np.array([True, False, True, False, False, False])
    assert O.found_share(hidden, np.array([9, 8, 1, 7, 0, 0])) == 0.5
    assert O.found_share(hidden, np.array([9, 1, 8, 7, 0, 0])) == 1.0


def test_the_plan_states_the_rules_the_script_applies():
    text = re.sub(r"\s+", " ", (ROOT / "docs/eph-orb.md").read_text(encoding="utf-8"))
    assert f"between {O.GATE_K[0]} and {O.GATE_K[1]} K" in text
    assert f"at most {O.NEEDED_RATIO:.2f} times" in text
    assert f"at least {O.NEEDED_PAIRS} of the 5 pairs" in text
    assert f"at least {round(100 * O.NEEDED_FOUND)} percentage points" in text
    assert f"best {round(100 * O.TOP_SHARE)}%" in text and f"below {O.LOCK_SHARE}" in text and O.LOCK_SALT in text
    assert O.ORB_WEIGHTS_SHA256 in text and "10,000 resamples" in text and O.RESAMPLES == 10_000
    assert O.BUNDLE_SHA256 and O.BUNDLE_SHA256 in text
    for verdict in ("VOID", "SPLIT", "ADOPT", "SPOTS", "SMALL", "NO GAIN"):
        assert f"**{verdict}**" in text


# --- a whole run, small --------------------------------------------------------------------------------------------

@pytest.fixture()
def small(tmp_path, monkeypatch):
    torch = pytest.importorskip("torch")
    torch.set_num_threads(1)
    monkeypatch.setenv("RTSC_LIVE", "0")
    monkeypatch.setattr(O, "MEMBERS", {19: {**O.MEMBERS[19], "hidden": 16, "conv": 2}, 7: {**O.MEMBERS[7], "hidden": 16, "conv": 2}})
    path = tmp_path / "bundle.npz"
    np.savez(path, **world())
    return path, tmp_path / "run"


def run(path, out, *extra):
    return O.main(["train", str(path), "--out", str(out), "--device", "cpu", "--expect-sha256", "", *extra])


def test_a_full_run_keeps_the_locked_and_the_best_rows_out_and_scores_once(small, monkeypatch):
    path, out = small
    seen, original = [], E.train_member

    def spy(torch, S, graphs, elem, cfg, seed, data, *rest, **more):
        seen.append((more["label"], np.concatenate([data["fit"], data["valid_t"].numpy()])))
        return original(torch, S, graphs, elem, cfg, seed, data, *rest, **more)

    monkeypatch.setattr(E, "train_member", spy)
    monkeypatch.setattr(O, "RESAMPLES", 50)
    monkeypatch.setattr(O.judge, "__defaults__", (50, *O.judge.__defaults__[1:]))
    assert run(path, out, "--epochs", "2", "--patience", "2") == 0
    b = np.load(path)
    role, tc = O.roles_of(b["eph_composition"], b["eph_split"]), np.expm1(b["eph_targets"][:, 2])
    p = np.load(out / "share/predictions.npz")
    line = float(p["top_from_k"])
    assert [s for s, _ in seen] == [f"{s} {a} network {i}" for s in ("main", "top") for i in (19, 7) for a in ("plain", "orb")]
    for label, rows in seen:
        assert set(role[rows]) == {"fit", "valid"}, label
        assert (tc[rows].max() < line) == label.startswith("top"), label
        assert label.startswith("top") or len(rows) == ((role == "fit") | (role == "valid")).sum()
    assert line == pytest.approx(np.quantile(tc[(role == "fit") | (role == "valid")], 0.95))
    assert list(p["ids"]) == list(b["eph_ids"][(role == "lock") | (role == "test")]) and p["main_orb"].shape[0] == 2
    result = json.loads((out / "share/result.json").read_text())
    assert result["rows"]["main fit"] == (role == "fit").sum() and result["error_ratio"] > 0
    before = len(seen)
    with pytest.raises(SystemExit, match="scored once"):
        run(path, out, "--epochs", "2", "--patience", "2")
    assert len(seen) == before


def test_scaling_comes_from_each_sets_own_training_rows_and_scoring_uses_the_same(small, monkeypatch):
    path, out = small
    b = np.load(path)
    graph = np.repeat(np.arange(len(b["graph_sites"])), b["graph_sites"])
    used, train, score = {}, E.train_member, E.member_outputs

    def train_spy(torch, S, graphs, elem, cfg, seed, data, *rest, **more):
        name = more["label"].split()[0]
        orb, y = graphs.orb.numpy(), data["Y"].numpy()
        mine = np.isin(graph, data["G"].numpy()[data["fit"]])
        for x in (orb[mine], y[data["fit"]]):
            assert np.allclose(x.mean(axis=0), 0, atol=2e-3) and np.allclose(x.std(axis=0), 1, atol=2e-3), name
        used[name] = (orb.copy(), y.copy(), data["fit"])
        return train(torch, S, graphs, elem, cfg, seed, data, *rest, **more)

    def score_spy(torch, S, graphs, elem, folder, chosen, gids, mean, std, device):
        orb, y, fit = used[folder.parent.name]
        raw = b["eph_targets"].astype(np.float64)
        assert np.array_equal(graphs.orb.numpy(), orb), folder
        assert np.allclose((raw - mean) / std, y, atol=1e-5), folder
        calls.append(len(gids))
        return score(torch, S, graphs, elem, folder, chosen, gids, mean, std, device)

    calls = []
    monkeypatch.setattr(E, "train_member", train_spy)
    monkeypatch.setattr(E, "member_outputs", score_spy)
    monkeypatch.setattr(O.judge, "__defaults__", (50, *O.judge.__defaults__[1:]))
    assert run(path, out, "--epochs", "2") == 0
    assert len(used["top"][2]) < len(used["main"][2]) and not np.array_equal(used["top"][0], used["main"][0])
    assert len(calls) == 8 and calls[4] == calls[7] > max(calls[:4])     # four checks on validation rows, then the scoring


@pytest.mark.parametrize("set_, arm", [("main", "plain"), ("top", "orb")])
def test_a_network_that_does_not_repeat_its_validation_error_stops_the_run_before_scoring(small, monkeypatch, set_, arm):
    torch = pytest.importorskip("torch")
    path, out = small
    seen, score = [], E.member_outputs

    def spoil(*args):
        if not seen:                                         # one saved network is changed after training
            file = out / "members" / set_ / arm / "007.pt"
            state = torch.load(file)
            state["head"]["0.weight"] *= 1.5
            torch.save(state, file)
        seen.append(len(args[6]))
        return score(*args)

    monkeypatch.setattr(E, "member_outputs", spoil)
    with pytest.raises(SystemExit, match=f"{set_} {arm} network 7 does not repeat"):
        run(path, out, "--epochs", "2")
    b = np.load(path)
    role = O.roles_of(b["eph_composition"], b["eph_split"])
    assert max(seen) <= (role == "valid").sum() and not (out / "share/predictions.npz").exists()


def test_a_prediction_that_is_not_finite_is_not_judged(small, monkeypatch):
    path, out = small
    calls, score = [], E.member_outputs

    def spoil(*args):
        calls.append(1)
        values = score(*args)
        if len(calls) == 8:                                  # the last of the four scoring calls, after the four checks
            values[0, 0, 0] = np.nan
        return values

    monkeypatch.setattr(E, "member_outputs", spoil)
    with pytest.raises(SystemExit, match="not finite; nothing was judged"):
        run(path, out, "--epochs", "1")
    assert len(calls) == 8 and not (out / "share/predictions.npz").exists() and not (out / "share/result.json").exists()


def test_a_missing_data_file_is_named(tmp_path, monkeypatch):
    pytest.importorskip("torch")
    monkeypatch.setenv("RTSC_LIVE", "0")
    with pytest.raises(SystemExit, match="eph-orb.npz in that folder first"):
        run(tmp_path / "eph-orb.npz", tmp_path / "out")


def test_a_network_without_a_finite_validation_error_is_not_kept(small, monkeypatch):
    path, out = small
    monkeypatch.setattr(E, "train_member", lambda *a, **k: ({"best_state": None, "valid_mse": float("inf")}, None))
    with pytest.raises(SystemExit, match="main plain network 19 never gave a finite validation error"):
        run(path, out)
    assert not list(out.glob("members/**/*.pt"))


def test_a_run_cut_off_in_its_first_network_does_not_go_on_with_another_file(small, monkeypatch, tmp_path):
    path, out = small

    def dies(*a, **k):
        raise RuntimeError("the machine went off")

    monkeypatch.setattr(E, "train_member", dies)
    with pytest.raises(RuntimeError, match="went off"):
        run(path, out)
    other = tmp_path / "other.npz"
    np.savez(other, **world(seed=1))
    with pytest.raises(SystemExit, match="was started with"):
        run(other, out)


def test_git_ignores_the_folder_of_the_data_file_and_of_the_runs():
    import subprocess
    if subprocess.run(["git", "rev-parse"], cwd=ROOT, capture_output=True).returncode:
        pytest.skip("not a git checkout")
    for path in (O.OUT, ROOT / "runs/orb-20261226/share/predictions.npz"):
        assert subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=ROOT).returncode == 0, path


def test_a_stopped_run_goes_on_and_ends_with_the_same_predictions(small, monkeypatch, tmp_path):
    path, out = small
    monkeypatch.setattr(O.judge, "__defaults__", (50, *O.judge.__defaults__[1:]))
    assert run(path, out, "--epochs", "2") == 0
    other, original, calls = tmp_path / "other", E.train_member, []

    def dies(*a, **k):
        calls.append(k["label"])
        if len(calls) == 4:
            raise KeyboardInterrupt
        return original(*a, **k)

    monkeypatch.setattr(E, "train_member", dies)
    with pytest.raises(KeyboardInterrupt):
        run(path, other, "--epochs", "2")
    assert not (other / "share/result.json").exists()
    with pytest.raises(SystemExit, match="was started with"):
        run(path, other, "--epochs", "3")
    assert run(path, other, "--epochs", "2") == 0
    assert len(calls) == 4 + 8 - 3                            # three were kept
    a, b = np.load(out / "share/predictions.npz"), np.load(other / "share/predictions.npz")
    assert all(np.array_equal(a[k], b[k]) for k in a.files)


def test_a_network_cut_short_by_the_hours_is_not_kept(small):
    path, out = small
    assert run(path, out, "--epochs", "2", "--hours", "0.05") == 3
    assert not list(out.glob("members/**/*.pt")) and not (out / "share/result.json").exists()


def test_a_rehearsal_never_touches_the_locked_or_the_test_rows(small):
    path, out = small
    assert run(path, out, "--profile", "smoke") == 0
    b = np.load(path)
    role = dict(zip(b["eph_ids"], O.roles_of(b["eph_composition"], b["eph_split"])))
    p = np.load(out / "share/predictions.npz")
    assert {role[i] for i in p["ids"]} == {"valid"}
    assert json.loads((out / "share/result.json").read_text())["verdict"].startswith("REHEARSAL")


def test_another_file_is_refused(small):
    path, out = small
    with pytest.raises(SystemExit, match="not the file this run was planned for"):
        O.main(["train", str(path), "--out", str(out), "--device", "cpu", "--expect-sha256", "0" * 64])
