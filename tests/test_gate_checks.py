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


@pytest.mark.parametrize("order, near, along_a", [
    ("fm", 1, 1), ("afm_a", -1, 1), ("afm_b", 1, 1), ("afm_c", -1, 1), ("afm_a_low", -1, 1)])
def test_lirun_orders_in_the_cell(order, near, along_a):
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


def _fake_out(path, energy, ru_moments, nat=12, absolute=None, extra="convergence has been achieved in  20 iterations\n"):
    """A minimal pw.x output with what orders_summary reads."""
    sites = "".join(f"      {i + 1}           {'Ru1' if m >= 0 else 'Ru2'}  tau(   {i + 1}) = (   0.0   0.0   0.0  )\n"
                    for i, m in enumerate(ru_moments))
    magn = "".join(f"     atom {i + 1:3d} (R=0.164)  charge= 14.0000  magn= {m:7.4f}\n" for i, m in enumerate(
        list(ru_moments) + [0.0] * (nat - len(ru_moments))))
    absolute = sum(abs(m) for m in ru_moments) if absolute is None else absolute
    text = (f"     number of atoms/cell      =           {nat}\n{sites}{magn}{extra}"
            + (f"!    total energy              =    {energy:.8f} Ry\n" if energy is not None else "")
            + f"     total magnetization       =     {sum(ru_moments):.2f} Bohr mag/cell\n"
            + f"     absolute magnetization    =     {absolute:.2f} Bohr mag/cell\n     JOB DONE.\n")
    path.write_text(text)


@pytest.fixture
def lirun_work(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "WORK", tmp_path)
    monkeypatch.setattr(G, "OUT_LIRUN", tmp_path / "docs" / "gate-checks-lirun.json")
    (tmp_path / "lirun").mkdir()
    return tmp_path / "lirun"


MEV = 1 / (G.RY_EV * 1000)                                               # one meV in Ry


def _all_orders(d, below_nm_mev_per_ru=0.0, moment=0.0, skip=(), override=None):
    _fake_out(d / "nm.out", -1000.0, [0.0] * 4)
    for o in G.LIRUN_ORDERS[1:] + G.LIRUN_LOW:
        if o in skip:
            continue
        cells = 2 if o.startswith("afm_chain") else 1
        signs = [1, 1, 1, 1] if o.startswith("fm") else [1, -1, 1, -1]
        energy = -1000.0 * cells + below_nm_mev_per_ru * 4 * cells * MEV
        _fake_out(d / f"{o}.out", energy, [moment * s for s in signs] * cells, nat=12 * cells)
    for o, kwargs in (override or {}).items():
        _fake_out(d / f"{o}.out", **kwargs)


def test_lirun_passes_when_every_order_collapses(lirun_work):
    _all_orders(lirun_work)
    assert G.cmd_summarize_lirun()["lirun_verdict"] == "pass"


def test_lirun_fails_on_a_clear_magnetic_order(lirun_work):
    _all_orders(lirun_work, below_nm_mev_per_ru=-20, moment=0.8, skip=("afm_chain_low",))   # fail needs no other order
    assert G.cmd_summarize_lirun(lirun_work / "x.json")["lirun_verdict"].startswith("fail")


@pytest.mark.parametrize("extra", ["     Maximum CPU time exceeded\n", "     convergence NOT achieved after 300 iterations: stopping\n"])
def test_lirun_paused_or_unconverged_order_is_not_done(lirun_work, extra):
    _all_orders(lirun_work, override={"afm_chain": {"energy": None, "ru_moments": [0.0] * 8, "nat": 24, "extra": extra}})
    out = G.cmd_summarize_lirun(lirun_work / "x.json")
    assert out["lirun"]["afm_chain"]["done"] is False and out["lirun_verdict"] == "incomplete"


def test_lirun_incomplete_summary_keeps_the_docs_name_free(lirun_work):
    _all_orders(lirun_work, skip=("afm_c",))
    with pytest.raises(SystemExit, match="incomplete"):
        G.cmd_summarize_lirun()
    assert not G.OUT_LIRUN.exists()


def test_lirun_near_the_line_is_marginal(lirun_work):
    _all_orders(lirun_work, below_nm_mev_per_ru=-3, moment=0.5)
    assert G.cmd_summarize_lirun(lirun_work / "x.json")["lirun_verdict"].startswith("marginal")


def test_lirun_cell_moment_counts_when_the_sphere_reads_low(lirun_work):
    # sphere moments 0.1 muB, but 1.2 muB per cell over 4 Ru = 0.3 muB per Ru, 10 meV/Ru below NM: fails
    _all_orders(lirun_work, override={"afm_a": {"energy": -1000.0 - 40 * MEV, "ru_moments": [0.1, -0.1, 0.1, -0.1],
                                                "absolute": 1.2}})
    out = G.cmd_summarize_lirun(lirun_work / "x.json")
    assert out["lirun"]["afm_a"]["moment_for_rule"] == 0.3 and out["lirun_verdict"].startswith("fail")


def test_lirun_low_start_inputs(tmp_path, monkeypatch):
    """build-lirun writes the second starts with the smaller moment and the same patterns."""
    if not G.STRUCTURES.is_file():
        pytest.skip("Materials Project structures are git-ignored and not on this machine")
    monkeypatch.setattr(G, "WORK", tmp_path)
    (tmp_path / "pp").mkdir()
    G.cmd_build_lirun()
    d = tmp_path / "lirun"
    assert sorted(p.stem for p in d.glob("*.in")) == sorted(G.LIRUN_ORDERS + G.LIRUN_LOW)
    low, high = (d / "afm_a_low.in").read_text(), (d / "afm_a.in").read_text()
    assert "starting_magnetization(3) = 0.15" in low and "starting_magnetization(4) = -0.15" in low
    assert low.split("ATOMIC_SPECIES")[1].replace("afm_a_low", "afm_a") == high.split("ATOMIC_SPECIES")[1]
    assert "6 7 4 0 0 0" in (d / "afm_chain_low.in").read_text()
    queue = (tmp_path / "lirun-queue.sh").read_text()
    assert queue.index("afm_chain pw") < queue.index("fm_low pw") and "convergence NOT achieved" in queue
