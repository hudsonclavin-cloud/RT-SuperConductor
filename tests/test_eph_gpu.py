import itertools
import sys
from pathlib import Path

import numpy as np
import pytest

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


# ---------------------------------------------------------------------------
# Our own phonon runs (scripts/bridge_phonon_records.py): opt-in, never held out, never under a public name

def small_world(tmp_path, monkeypatch):
    """A made-up release of two entries, the matching structure bundle, and a records folder with one row to train on."""
    import csv
    import gzip
    import json

    import structure_gpu as G
    from pymatgen.core import Lattice, Structure
    weak = np.load(E.WEAK_BUNDLE, allow_pickle=False)
    index = {str(s): i for i, s in enumerate(weak["elem_symbols"])}

    def folder(where, items):
        where.mkdir(parents=True)
        with gzip.open(where / "table.csv.gz", "wt", newline="", encoding="utf-8") as handle:
            w = csv.writer(handle)
            w.writerow(["mat_id", "composition", "imag", "lambda", "wlog_k", "tc_allen_dynes_mu010"])
            w.writerows([i, c, "False", lam, 200, tc] for i, c, _, lam, tc in items)
        with gzip.open(where / "structures-000.jsonl.gz", "wt", encoding="utf-8") as handle:
            for i, _, s, _, _ in items:
                handle.write(json.dumps({"mat_id": i, "structure": s.as_dict()}) + "\n")

    def cell(a, b):
        return Structure(Lattice.cubic(3.2), [a, b], [[0, 0, 0], [.5, .5, .5]])

    folder(tmp_path / "release", [("agm1", "C:0.500;Nb:0.500", cell("Nb", "C"), 0.8, 9), ("agm2", "Nb:0.500;Zr:0.500", cell("Nb", "Zr"), 0.7, 6)])
    folder(tmp_path / "hazel-eph-x/train", [("ours", "Al:0.500;Nb:0.500", cell("Nb", "Al"), 0.6, 5)])
    folder(tmp_path / "hazel-eph-x/check", [("ours", "Al:0.500;Nb:0.500", cell("Nb", "Al"), 0.6, 5),
                                            ("held-out", "N:0.500;Nb:0.500", cell("Nb", "N"), 0.5, 4)])
    old = G.stack_graphs([G.graph_of(cell("Cu", "Zn"), index)])
    old.update({k: weak[k] for k in ("elem_features", "elem_symbols", "cutoff_angstrom", "max_neighbors")})
    np.savez(tmp_path / "structures.npz", **old, cand_new_graph=np.array([0]), cand_new_keys=np.array(["Cu:0.500;Zn:0.500"]))
    monkeypatch.setattr(E, "EPH", tmp_path / "release")
    monkeypatch.setattr(E, "STRUCTURE_BUNDLE", tmp_path / "structures.npz")
    monkeypatch.setattr(E, "OUT", tmp_path / "eph.npz")
    return tmp_path / "hazel-eph-x"


def test_export_is_unchanged_without_our_runs_and_adds_them_only_when_asked(tmp_path, monkeypatch):
    records = small_world(tmp_path, monkeypatch)
    E.main(["export", "--workers", "1"])
    plain = np.load(tmp_path / "eph.npz")
    assert list(plain["eph_ids"]) == ["agm1", "agm2"] and "private_rows" not in plain.files
    assert not (tmp_path / "hazel-eph-train.npz").exists()
    before = (tmp_path / "eph.npz").read_bytes()

    E.main(["export", "--workers", "1", "--extra-records", str(records)])
    ours = np.load(tmp_path / "hazel-eph-train.npz")
    assert list(ours["eph_ids"]) == ["agm1", "agm2", "ours"] and list(ours["eph_split"]) == ["fit", "test", "fit"]
    assert int(ours["private_rows"]) == 1 and np.allclose(ours["eph_targets"][2], [0.6, np.log(200), np.log(6)])
    assert ours["graph_volume_per_atom"][ours["eph_graph"][2]] == np.float32(3.2 ** 3 / 2)
    assert (tmp_path / "eph.npz").read_bytes() == before         # the ordinary bundle is not touched


def test_a_held_out_or_repeated_row_is_refused_by_the_export_too(tmp_path, monkeypatch):
    records = small_world(tmp_path, monkeypatch)
    (records / "train").rename(records / "kept")
    (records / "check").rename(records / "train")                # as if the bridge had let the held-out row through
    with pytest.raises(SystemExit, match="held-out may not train"):
        E.main(["export", "--workers", "1", "--extra-records", str(records)])
    (records / "train").rename(records / "check")
    (records / "kept").rename(records / "train")
    with pytest.raises(SystemExit, match="ours may not train"):
        E.extra_rows(records, {"ours": None})
    assert not (tmp_path / "hazel-eph-train.npz").exists()


def test_the_check_bundle_never_joins_the_test_rows(tmp_path, monkeypatch):
    records = small_world(tmp_path, monkeypatch)
    E.main(["export-check", str(records)])
    b = np.load(records / "hazel-eph-check.npz")
    assert list(b["pred_ids"]) == ["held-out", "ours"] and int(b["private_rows"]) == 2
    assert set(b["pred_split"]) == {"check"}                     # cmd_predict adds rows marked "test" to a run's test score
    assert set(np.load(E.WEAK_BUNDLE).files) <= set(b.files)     # the keys predict reads from the committed weak bundle


def test_train_and_predict_refuse_a_public_name_for_what_holds_our_runs(tmp_path, monkeypatch):
    import hashlib
    import json
    from types import SimpleNamespace
    records = small_world(tmp_path, monkeypatch)
    E.main(["export", "--workers", "1", "--extra-records", str(records)])
    E.main(["export-check", str(records)])
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace())  # the refusal comes before any use of PyTorch
    monkeypatch.setitem(sys.modules, "structure_gpu_train", SimpleNamespace(pick_device=lambda *a: "cpu"))
    private, public = tmp_path / "hazel-eph-train.npz", tmp_path / "eph.npz"
    with pytest.raises(SystemExit, match="1 private rows"):
        E.main(["train", str(private), "--out", str(tmp_path / "eph-new")])
    assert not (tmp_path / "eph-new").exists()

    E.main(["export", "--workers", "1"])
    run = tmp_path / "run"
    (run / "share").mkdir(parents=True)
    (run / "state.json").write_text("{}")
    for bundle, train in ((records / "hazel-eph-check.npz", public), (E.WEAK_BUNDLE, private)):
        (run / "share/result.json").write_text(json.dumps({"bundle_sha256": hashlib.sha256(train.read_bytes()).hexdigest()}))
        with pytest.raises(SystemExit, match="private rows"):
            E.main(["predict", str(bundle), "--run", str(run), "--train-bundle", str(train), "--out", str(tmp_path / "scores")])
    assert E.need_private_out(tmp_path / "scores", np.load(public)) == 0
    assert E.need_private_out(tmp_path / "hazel-eph-scores", np.load(private)) == 1


def test_the_screen_of_an_export_with_our_runs_shows_counts_and_names_only(tmp_path, monkeypatch, capsys):
    import json
    records = small_world(tmp_path, monkeypatch)
    E.main(["export", "--workers", "1"])
    assert "test_mae_of_fit_median_k" in json.loads(capsys.readouterr().out)        # the public bundle's report is unchanged
    E.main(["export", "--workers", "1", "--extra-records", str(records)])
    said = json.loads(capsys.readouterr().out)
    assert said["private_rows"] == 1 and not [k for k in said if "mae" in k]


def fake_torch(monkeypatch):
    """Stand-ins for PyTorch and the network, so what train and predict write and print is tested on every machine."""
    from types import SimpleNamespace
    said = []
    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(as_tensor=lambda a, device=None: a, save=lambda s, path: Path(path).write_bytes(b"x")))
    monkeypatch.setitem(sys.modules, "structure_gpu_train", SimpleNamespace(
        pick_device=lambda *a: "cpu", Graphs=lambda *a: None, device_info=lambda *a: {}, log=lambda m: (said.append(m), print(m))))
    monkeypatch.setattr(E, "rescale_glob", lambda *a: None)
    monkeypatch.setattr(E, "train_member", lambda *a, **k: ({"best_state": {}, "valid_mse": 0.4321, "valid_mse_tc": 0.8765}, None))
    monkeypatch.setattr(E, "member_outputs", lambda torch, S, graphs, elem, folder, chosen, gids, *a: np.stack(
        [np.full((len(gids), 3), [0.7531, 5.0, 2.4680 + 0.01 * k]) for k in range(2)]))
    return said


ONE_ROW = pytest.mark.filterwarnings("ignore::RuntimeWarning")   # a spread or a correlation of one row


def trained(tmp_path, monkeypatch, *export) -> tuple[Path, Path]:
    """A run of cmd_train on the made-up world, with stand-ins for the network. Returns the bundle and the run."""
    records = small_world(tmp_path, monkeypatch)
    E.main(["export", "--workers", "1", *(["--extra-records", str(records)] if export else [])])
    bundle = tmp_path / ("hazel-eph-train.npz" if export else "eph.npz")
    b = dict(np.load(bundle))
    b["eph_split"] = np.array(["fit", "valid", "fit"][:len(b["eph_ids"])])          # a smoke run scores validation rows
    np.savez(bundle, **b)
    run = tmp_path / ("hazel-eph-run" if export else "run")
    E.main(["train", str(bundle), "--out", str(run), "--profile", "smoke", "--device", "cpu"])
    return bundle, run


PREDICTED = ("0.7531", "2.468", "10.8", "10.9", "11.", "0.4321", "0.8765", "mae", "auc", "quartiles", "MSE")     # exp(2.468) - 1 = 10.8


@ONE_ROW
def test_only_a_public_run_starts_the_live_page_and_the_phone_display(tmp_path, monkeypatch):
    fake_torch(monkeypatch)
    started = []
    monkeypatch.setattr(E.live, "start", lambda out: started.append(Path(out).name))
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    trained(tmp_path / "a", monkeypatch, "private")
    assert started == []
    trained(tmp_path / "b", monkeypatch)
    assert started == ["run"]


@ONE_ROW
def test_a_private_training_run_keeps_its_scores_off_the_screen(tmp_path, monkeypatch, capsys):
    import json
    fake_torch(monkeypatch)
    _, run = trained(tmp_path, monkeypatch, "ours")
    said = capsys.readouterr().out.split('"bundle"')[1].replace(str(tmp_path), "")   # what train printed, after the export
    result = json.loads((run / "share/result.json").read_text())
    assert result["private_rows"] == 1 and result["test"]["tc_mae_k"] > 0
    assert not [v for v in PREDICTED if v in said] and "member 1 finished" in said and "1 private rows" in said
    log = (run / "share/log.txt").read_text()                    # the private folder's own log keeps them
    assert "0.4321" in log and "tc_mae_k" in log


@ONE_ROW
def test_a_public_training_run_still_shows_its_scores(tmp_path, monkeypatch, capsys):
    import json
    fake_torch(monkeypatch)
    _, run = trained(tmp_path, monkeypatch)
    said = capsys.readouterr().out
    assert "validation MSE 0.4321, Tc column 0.8765" in said and "tc_mae_k" in said
    assert "private_rows" not in json.loads((run / "share/result.json").read_text())


@ONE_ROW
def test_a_prediction_for_our_runs_stays_off_the_screen_and_names_its_test_rows(tmp_path, monkeypatch, capsys):
    import hashlib
    import json
    fake_torch(monkeypatch)
    bundle, run = trained(tmp_path, monkeypatch)
    E.main(["export-check", str(tmp_path / "hazel-eph-x")])
    capsys.readouterr()
    out = tmp_path / "hazel-eph-scores"
    E.main(["predict", str(tmp_path / "hazel-eph-x/hazel-eph-check.npz"), "--run", str(run), "--train-bundle", str(bundle), "--out", str(out)])
    said = capsys.readouterr().out
    assert json.loads(said) == dict(rows=2, private_rows=2, written=str(out))
    summary, saved = json.loads((out / "summary.json").read_text()), np.load(out / "predictions.npz")
    assert summary["private_rows"] == 2 and summary["tc_mae_k"] > 0 and np.allclose(saved["pred"][:, 0], 0.7531)
    test_rows = (run / "share/test_predictions.npz").read_bytes()
    assert str(saved["test_predictions_sha256"]) == hashlib.sha256(test_rows).hexdigest()

    E.main(["predict", str(E.WEAK_BUNDLE), "--run", str(run), "--train-bundle", str(bundle), "--out", str(tmp_path / "weak")])
    assert "predicted_tc_k_quartiles" in json.loads(capsys.readouterr().out)         # a public bundle prints as before


# ---------------------------------------------------------------------------
# Scripts that write files from a run's predictions

def note(folder, name="result.json", **content):
    import json
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(json.dumps(content))
    return folder


def test_a_run_that_saw_our_runs_is_read_into_guarded_names_only(tmp_path):
    public, private = note(tmp_path / "a", rows=3), note(tmp_path / "b", private_rows=2)
    good, bad = tmp_path / "hazel-eph-read.csv", tmp_path / "candidates.csv"
    assert E.run_note(public, "result.json", bad)["rows"] == 3
    assert E.run_note(note(tmp_path / "c", private_rows=0), "result.json", bad) == {"private_rows": 0}
    assert E.run_note(private, "result.json", good)["private_rows"] == 2
    for outputs in ((bad,), (good, bad), ()):
        with pytest.raises(SystemExit, match="saw private rows"):
            E.run_note(private, "result.json", *outputs)
    (private / "result.json").unlink()                           # a copy of share/ that lost its result.json
    for outputs in ((bad,), (good,)):
        with pytest.raises(SystemExit, match="has no result.json"):
            E.run_note(private, "result.json", *outputs)


def test_the_comparisons_that_write_under_docs_refuse_such_a_run(tmp_path, monkeypatch):
    import local_gpu as G
    import structure_gpu as SG
    assert G.result_folder(str(note(tmp_path / "a", "run.json"))) == tmp_path / "a"
    with pytest.raises(SystemExit, match="saw private rows"):
        G.result_folder(str(note(tmp_path / "b", "run.json", private_rows=1)))
    monkeypatch.setattr(G, "RETURNED", tmp_path / "nowhere")
    with pytest.raises(SystemExit, match="saw private rows"):
        SG.cmd_compare(str(note(tmp_path / "hazel-eph-run", "summary.json", jobs=[], private_rows=1)))
    with pytest.raises(SystemExit, match="has no summary.json"):
        SG.cmd_compare(str(tmp_path / "a"))


def eph_run(folder, tmp_path, monkeypatch, **extra):
    """A made-up run and the made-up tables that scripts/eph_read.py reads beside it."""
    import csv
    import gzip
    import eph_read as ER
    note(folder, fit_max_sites=20, test={"auc_tc_at_least_10k": 0.9, "tc_mae_k": 1.0, "tc_mae_k_fit_median_baseline": 5.0}, **extra)
    n, names = 40, np.array(E.TARGETS)
    tc = np.linspace(0, 40, n)
    y = np.stack([np.full(n, 0.6), np.full(n, 5.0), np.log1p(tc)], 1)
    np.savez(folder / "test_predictions.npz", ids=np.array([f"agm{k}" for k in range(n)]), true=y, pred=y, ln1p_tc_spread=np.linspace(0, 1, n), target_names=names)
    for name, key in (("made_metals", "mp-1"), ("shortlist_pool", "mp-2")):
        np.savez(folder / f"candidates_{name}.npz", keys=np.array([key]), pred=np.array([[0.7531, 5.0, np.log1p(17.77)]]),
                 ln1p_tc_spread=np.array([0.1]), target_names=names, sites=np.array([2]), rarest_element_fit_graphs=np.array([99]))
    with gzip.open(tmp_path / "table.csv.gz", "wt", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle)
        w.writerow(["mat_id", "composition", "imag", "lambda", "wlog_k", "tc_allen_dynes_mu010"])
        w.writerows([f"agm{k}", f"C:0.500;{'Nb' if k % 2 else 'Ta'}:0.500", "False", 0.6, 150, tc[k]] for k in range(n))
    with gzip.open(tmp_path / "mp.csv.gz", "wt", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle)
        w.writerow(["mp_id", "formula", "is_metal", "is_magnetic", "total_magnetization_mub", "energy_above_hull_ev_per_atom", "known_match", "icsd_ids"])
        w.writerows([["mp-1", "NbAl", "True", "False", "", "0.01", "", ""], ["mp-2", "NbN", "True", "False", "", "0.01", "", ""]])
    (tmp_path / "pool.csv").write_text("mp_id\nmp-2\n")
    for key, value in (("EPH", "table.csv.gz"), ("MP", "mp.csv.gz"), ("POOL", "pool.csv"), ("OUT_JSON", "docs.json"), ("OUT_CSV", "docs.csv")):
        monkeypatch.setattr(ER, key, tmp_path / value)
    return ER


def test_the_reading_of_a_public_run_is_as_before(tmp_path, monkeypatch, capsys):
    import json
    ER = eph_run(tmp_path / "share", tmp_path, monkeypatch)
    assert ER.main([str(tmp_path / "share")]) == 0
    said = capsys.readouterr().out
    assert "private_rows" not in json.loads((tmp_path / "docs.json").read_text())
    assert "17.77" in (tmp_path / "docs.csv").read_text() and "net Tc  17.77 K" in said


def test_the_reading_of_a_private_run_reaches_no_public_file_and_no_screen(tmp_path, monkeypatch, capsys):
    import check_hazel_privacy as chk
    ER = eph_run(tmp_path / "share", tmp_path, monkeypatch, private_rows=1)
    for name in ("docs.json", "docs.csv"):
        (tmp_path / name).write_text("the record of an earlier run")
    with pytest.raises(SystemExit, match="saw private rows"):
        ER.main([str(tmp_path / "share")])
    with pytest.raises(SystemExit, match="saw private rows"):
        ER.main([str(tmp_path / "share"), str(tmp_path / "read")])
    out = tmp_path / "hazel-eph-read"
    assert ER.main([str(tmp_path / "share"), str(out)]) == 0
    said = capsys.readouterr().out.replace(str(tmp_path), "")
    assert "17.77" in (tmp_path / "hazel-eph-read.csv").read_text()
    assert not [v for v in ("17.77", "0.753", "NbN", "NbAl", "auc", "mae") if v in said] and "2 rows written" in said
    assert chk.content_problems("docs/renamed.json", (tmp_path / "hazel-eph-read.json").read_text().splitlines(), set())
    (tmp_path / "share/result.json").unlink()
    with pytest.raises(SystemExit, match="has no result.json"):
        ER.main([str(tmp_path / "share")])
    assert {(tmp_path / name).read_text() for name in ("docs.json", "docs.csv")} == {"the record of an earlier run"}
