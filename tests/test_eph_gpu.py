import itertools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import eph_gpu as E  # noqa: E402


def test_split_depends_only_on_the_element_set():
    assert E.split_of("Nb:0.667;Zr:0.333") == E.split_of("Zr:0.5;Nb:0.5")
    shares = [E.split_of(f"{a}:0.5;{b}:0.5") for a, b in itertools.combinations(["H", "Li", "B", "C", "N", "Mg", "Al", "Si",
                                                                                 "Ca", "Sc", "Ti", "V", "Nb", "Mo"], 2)]
    assert set(shares) == {"fit", "valid", "test"}


def test_auc_matches_pair_counting_with_ties():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 60).astype(float)
    s = rng.integers(0, 6, 60).astype(float)
    pairs = [(1.0 if a > b else 0.5 if a == b else 0.0) for a, ya in zip(s, y) for b, yb in zip(s, y) if ya == 1 and yb == 0]
    assert abs(E.auc(y, s) - np.mean(pairs)) < 1e-12
    assert np.allclose(E.ranks(np.array([3.0, 1.0, 3.0, 2.0])), [2.5, 0.0, 2.5, 1.0])


def test_settings_are_drawn_without_repeats():
    grid = E.configs(0)
    assert len(grid) == int(np.prod([len(v) for v in E.GRID.values()]))
    assert len({tuple(sorted(c.items())) for c in grid}) == len(grid)
    assert grid == E.configs(0) and grid != E.configs(1)


def test_a_sleep_is_charged_as_one_usual_epoch():
    said = []
    clock = E.Clock(spent=100.0, budget=3600.0, say=said.append)
    for _ in range(6):
        clock.charge(10.0, epoch=True)
    assert clock.charge(7 * 3600.0, epoch=True) == 10.0          # a 7 h gap mid-member
    assert abs(clock.spent - 170.0) < 1e-9 and said
    assert clock.charge(50.0, epoch=True) == 50.0                # slower epochs are charged in full


def test_recorded_reading_matches_the_run_it_reads():
    import json
    root = Path(__file__).resolve().parents[1]
    for name in ("docs/eph-surrogate.json", "docs/eph-surrogate-2026-11-29.json"):  # first and corrected readings
        reading = json.loads((root / name).read_text())
        run = json.loads((root / reading["run"] / "result.json").read_text())["test"]
        rule = reading["rule"]
        assert rule["auc_tc_at_least_10k"] == run["auc_tc_at_least_10k"] and rule["tc_mae_k"] == run["tc_mae_k"]
        assert rule["needs_at_most"] == round(0.7 * run["tc_mae_k_fit_median_baseline"], 3)
        assert rule["ensemble_used"] == (run["auc_tc_at_least_10k"] >= 0.85 and run["tc_mae_k"] <= rule["needs_at_most"])


def test_glob_scaling_matches_the_training_graphs():
    torch = __import__("pytest").importorskip("torch")
    import structure_gpu_train as S
    rng = np.random.default_rng(3)
    n = 7
    bundle = {"node_offsets": np.arange(n + 1, dtype=np.int64), "edge_offsets": np.arange(n + 1, dtype=np.int64),
              "node_species": np.zeros((n, 4), np.int16), "node_occ": np.ones((n, 4), np.float16),
              "edge_src": np.zeros(n, np.int16), "edge_dst": np.zeros(n, np.int16), "edge_dist": np.ones(n, np.float16),
              "graph_volume_per_atom": rng.uniform(8, 30, n).astype(np.float32),
              "graph_sites": rng.integers(1, 40, n).astype(np.int16)}
    graphs = S.Graphs(torch, bundle, torch.device("cpu"))
    part = {k: v for k, v in bundle.items()}
    part["graph_volume_per_atom"], part["graph_sites"] = bundle["graph_volume_per_atom"][:3], bundle["graph_sites"][:3]
    small = S.Graphs(torch, {**part, "node_offsets": bundle["node_offsets"][:4], "edge_offsets": bundle["edge_offsets"][:4]},
                     torch.device("cpu"))
    assert not np.allclose(small.glob.numpy(), graphs.glob.numpy()[:3])      # scaling on its own would differ
    E.rescale_glob(torch, small, part, bundle, torch.device("cpu"))
    assert np.allclose(small.glob.numpy(), graphs.glob.numpy()[:3], atol=1e-6)
