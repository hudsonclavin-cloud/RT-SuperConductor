"""scripts/gate_checks.py summarize: an earlier summary under docs/ is never replaced (AGENTS.md)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gate_checks as G  # noqa: E402


@pytest.fixture
def empty_work(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "WORK", tmp_path / "work")                   # no runs: an empty summary
    monkeypatch.setattr(G, "OUT", tmp_path / "docs" / "gate-checks.json")
    (tmp_path / "docs").mkdir()
    return tmp_path


def test_writes_a_new_file(empty_work):
    out = G.cmd_summarize()
    assert json.loads(G.OUT.read_text()) == out


def test_same_content_is_not_a_change(empty_work):
    G.cmd_summarize()
    before = G.OUT.read_text()
    G.cmd_summarize()
    assert G.OUT.read_text() == before


def test_refuses_to_replace_an_earlier_summary(empty_work):
    G.OUT.write_text('{"earlier": true}\n')
    with pytest.raises(SystemExit, match="refusing to replace"):
        G.cmd_summarize()
    assert G.OUT.read_text() == '{"earlier": true}\n'
    dated = empty_work / "docs" / "gate-checks-2026-11-29.json"
    out = G.cmd_summarize(dated)
    assert json.loads(dated.read_text()) == out


def test_dated_summary_is_reproduced(tmp_path):
    """The dated file is what summarize gives on the finished runs, when they are on this machine."""
    if not (G.WORK / "la3cr2n6" / "afm_checker.out").is_file():
        pytest.skip("gate-check runs are git-ignored and not on this machine")
    out = G.cmd_summarize(tmp_path / "now.json")
    dated = ROOT / "docs/gate-checks-2026-11-29-all-orders.json"
    assert out == json.loads(dated.read_text())
    assert (tmp_path / "now.json").read_bytes() == dated.read_bytes()


def test_line_endings_count_as_a_change(empty_work):
    G.cmd_summarize()
    G.OUT.write_bytes(G.OUT.read_bytes().replace(b"\n", b"\r\n"))
    with pytest.raises(SystemExit, match="refusing to replace"):
        G.cmd_summarize()


def test_missing_folder_is_made(empty_work):
    out = G.cmd_summarize(empty_work / "new" / "dir" / "s.json")
    assert json.loads((empty_work / "new" / "dir" / "s.json").read_text()) == out


@pytest.mark.parametrize("argv", [["Summarize"], ["summarize", "a.json", "b.json"], ["summarize", ""], ["build", "x"]])
def test_command_line_rejects_bad_arguments(argv):
    import subprocess
    run = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/gate_checks.py"), *argv],
                         capture_output=True, text=True, timeout=60)
    assert run.returncode != 0 and "usage:" in run.stderr


# LiRuN, Materials Project mp-aaacgoop (Pnma), as in data/raw/mp-structures; 12 sites.
LIRUN_FRAC = [("Li", (0.25, 0.7287, 0.4893)), ("Li", (0.25, 0.7713, 0.9893)), ("Li", (0.75, 0.2713, 0.5107)),
              ("Li", (0.75, 0.2287, 0.0107)), ("Ru", (0.25, 0.4616, 0.7443)), ("Ru", (0.25, 0.0384, 0.2443)),
              ("Ru", (0.75, 0.5384, 0.2557)), ("Ru", (0.75, 0.9616, 0.7557)), ("N", (0.25, 0.1388, 0.8645)),
              ("N", (0.25, 0.3612, 0.3645)), ("N", (0.75, 0.8612, 0.1355)), ("N", (0.75, 0.6388, 0.6355))]


def _lirun(double=False):
    pymatgen = pytest.importorskip("pymatgen.core")                       # skips only the LiRuN tests
    s = pymatgen.Structure(pymatgen.Lattice.orthorhombic(2.953141, 4.747631, 9.725969),
                           [e for e, _ in LIRUN_FRAC], [f for _, f in LIRUN_FRAC])
    if double:
        s.make_supercell([2, 1, 1])
    return s


def _ru_pairs(s, signs, lo, hi):
    """(sign product) for every Ru-Ru pair with a distance in [lo, hi] angstrom."""
    out = []
    for i, site in enumerate(s):
        if site.specie.symbol != "Ru":
            continue
        for n in s.get_neighbors(site, hi + 0.01):
            if n.specie.symbol == "Ru" and lo <= n.nn_distance <= hi:
                out.append(signs[i] * signs[n.index])
    return out


@pytest.mark.parametrize("order, near, along_a, other_slab", [
    ("fm", 1, 1, 1), ("afm_a", -1, 1, None), ("afm_b", 1, 1, None), ("afm_c", -1, 1, None)])
def test_lirun_orders_in_the_cell(order, near, along_a, other_slab):
    s = _lirun()
    signs = G.lirun_signs(s, order)
    assert all(p == near for p in _ru_pairs(s, signs, 2.79, 2.81))       # the four 2.80 A neighbours in a slab
    assert all(p == along_a for p in _ru_pairs(s, signs, 2.94, 2.96))    # the two neighbours along a
    ru = [x for x in signs if x]
    assert len(ru) == 4 and (sum(ru) == 4 if order == "fm" else sum(ru) == 0)


def test_lirun_slab_phases_differ_between_a_b_and_c():
    s = _lirun()
    by_slab = {}
    for order in ("afm_a", "afm_b", "afm_c"):
        signs = G.lirun_signs(s, order)
        by_slab[order] = tuple(int(signs[i]) for i, site in enumerate(s) if site.specie.symbol == "Ru")
    assert len(set(by_slab.values())) == 3                                # three different arrangements
    # afm_b: the Ru of one slab (z near 3/4) share a sign, the other slab the opposite one
    signs = G.lirun_signs(s, "afm_b")
    upper = {signs[i] for i, site in enumerate(s) if site.specie.symbol == "Ru" and site.frac_coords[2] > 0.5}
    lower = {signs[i] for i, site in enumerate(s) if site.specie.symbol == "Ru" and site.frac_coords[2] < 0.5}
    assert len(upper) == 1 and len(lower) == 1 and upper != lower


def test_lirun_chain_order_alternates_along_a_only():
    s = _lirun(double=True)
    signs = G.lirun_signs(s, "afm_chain")
    assert all(p == -1 for p in _ru_pairs(s, signs, 2.94, 2.96))         # along a: opposite
    near = _ru_pairs(s, signs, 2.79, 2.81)
    assert near.count(1) == near.count(-1)                                # in a slab: half and half
    assert sum(x for x in signs if x) == 0
