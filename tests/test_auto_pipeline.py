"""
test_auto_pipeline.py

Integration-level tests that actually run AUTO-07p continuation -- unlike
test_pipeline.py, these need a built AUTO-07p (scripts/build_auto.sh, or
AUTO_DIR pointing at an existing install). They are skipped otherwise.

Each test here costs at least one real AUTO continuation run, so this file
is intentionally separate from test_pipeline.py and slower (seconds to
tens of seconds per test rather than milliseconds). Run it on its own:

    pytest tests/test_auto_pipeline.py -v -s

The model is models/pdp_mm_bistable.txt read as a plain XPP file, with its
three parameter sets (tests/xpp_sets.py).
"""
import json

import numpy as np

import pytest

from dynalyst.regime.batch_lhs_runner import compute_bifurcation, classify_signature
from tests import xpp_sets

pytestmark = pytest.mark.auto


def _compute(tmp_path, values, name, params=None):
    path = xpp_sets.write_xpp(tmp_path / f"{name}.ode", values)
    return compute_bifurcation(dict(params or values), 'ATOT', (0.1, 200), 'APP', xpp_sets.parsed(path))


# ---------------------------------------------------------------------------
# compute_bifurcation -- one real AUTO run per parameter set (not sampled),
# so these are the "does the pipeline even work" checks before trusting any
# LHS batch result.
# ---------------------------------------------------------------------------

def test_compute_bifurcation_pitchfork_runs_and_returns_branches(tmp_path):
    all_branches, special = _compute(tmp_path, xpp_sets.PITCHFORK, 'pf_e2e')
    assert len(all_branches) >= 1


def test_compute_bifurcation_markevich_finds_bistability(tmp_path):
    """The Markevich set is the model's original bistability example
    (Markevich et al.) -- its own paper's parameters are expected to show
    the classic S-shaped 2-LP fold structure. If this fails, something
    upstream (steady-state guess, codegen, branch switching) regressed for
    a case we independently know should be bistable."""
    all_branches, special = _compute(tmp_path, xpp_sets.MARKEVICH, 'markevich_e2e')
    sig = classify_signature(special)
    assert 'LP' in sig, (
        f"Expected the Markevich set's own parameters to show a fold "
        f"(LP) structure, got signature={sig!r}. This is the known-good "
        f"case, so if this fails the bug is upstream of any LHS sampling.")


def test_compute_bifurcation_transcritical_runs(tmp_path):
    all_branches, special = _compute(tmp_path, xpp_sets.TRANSCRITICAL, 'tc_e2e')
    assert len(all_branches) >= 1


# ---------------------------------------------------------------------------
# one diagram of an XPP file (not through the LLM agent: no API key needed)
# ---------------------------------------------------------------------------

def test_bifurcation_of_the_xpp_file(tmp_path, monkeypatch):
    from dynalyst.analysis.bifurcation_auto import run_bifurcation_analysis
    monkeypatch.chdir(tmp_path)
    path = xpp_sets.write_xpp(tmp_path / 'pf.ode', xpp_sets.PITCHFORK)
    result = json.loads(run_bifurcation_analysis(path, param_name='ATOT', plot_state='APP', _cycles=False))
    assert 'BP' in [p['type'] for p in result['bifurcation_points']]


# ---------------------------------------------------------------------------
# LHS around the pitchfork set
# ---------------------------------------------------------------------------

def test_pitchfork_lhs_batch_converges(tmp_path):
    """An LHS batch around the pitchfork set converges. Its samples show no branch point,
    and rightly so: see test_pitchfork_exists_only_while_the_set_stays_symmetric."""
    from dynalyst.regime.batch_lhs_runner import run_lhs_batch_for_model
    path = xpp_sets.write_xpp(tmp_path / 'pf.ode', xpp_sets.PITCHFORK)
    out = run_lhs_batch_for_model(path, n_samples=15, bif_param='ATOT', y_species='APP',
                                  param_range=(0.1, 200), spread_factor=1.2, seed=0)
    results = out[0] if isinstance(out, tuple) else out
    successes = [r for r in results if r['error'] is None]
    assert len(successes) > 0, (
        f"All {len(results)} pitchfork samples failed to converge at all "
        f"(spread_factor=1.2) -- see the r['error'] entries.")
    # The pitchfork set is symmetric (km1 = km5, km3 = km7, k2 = k6, k4 = k8), and a
    # pitchfork exists only under that symmetry. LHS varies each parameter on its own, which
    # breaks it: the pitchfork unfolds (imperfect bifurcation), the branch followed has no
    # branch point, and 'none' is the right answer for those samples.


def test_pitchfork_exists_only_while_the_set_stays_symmetric():
    import json
    from dynalyst.analysis.bifurcation_auto import run_bifurcation_analysis
    base = {k: v for k, v in xpp_sets.PITCHFORK.items() if k != "ATOT"}

    def points(fixed):
        d = json.loads(run_bifurcation_analysis("pitchfork_model.xml", param_name="ATOT",
                                                param_min=0.05, param_max=199,
                                                fixed_params=fixed, _cycles=False))
        assert not d.get("error"), d.get("error")
        return [p["type"] for p in d["bifurcation_points"]]

    assert points(base) == ["BP"]                                   # symmetric: pitchfork
    assert "BP" not in points({**base, "k2": 0.0105})               # symmetry broken: unfolds
    assert points({**base, "k2": 0.0105, "k6": 0.0105}) == ["BP"]   # kept: pitchfork again


# ---------------------------------------------------------------------------
# the diagram's window and its drawing (2026-12-03 fixes)
# ---------------------------------------------------------------------------

def _diagram(tmp_path, monkeypatch, **kw):
    """One diagram of the Markevich set without cycles; returns (result, windows given to
    AUTO, the equilibrium lines drawn)."""
    from dynalyst.analysis import bifurcation_auto as ba
    monkeypatch.chdir(tmp_path)
    windows, figs = [], []
    write = ba._write_constants_file

    def record(model, param_name, param_min, param_max, *a, **k):
        windows.append((param_name, param_min, param_max))
        return write(model, param_name, param_min, param_max, *a, **k)
    monkeypatch.setattr(ba, "_write_constants_file", record)
    close = ba.plt.close
    monkeypatch.setattr(ba.plt, "close", lambda fig=None: (figs.append(fig), close(fig)))
    path = xpp_sets.write_xpp(tmp_path / 'mk.ode', xpp_sets.MARKEVICH)
    result = json.loads(ba.run_bifurcation_analysis(path, param_name='ATOT', plot_state='APP',
                                                    _cycles=False, **kw))
    lines = [ln.get_xydata() for f in figs if f is not None for ln in f.axes[0].lines
             if ln.get_color() in ("black", "red") and len(ln.get_xydata()) > 1]
    return result, windows, lines


def test_stretches_of_a_branch_share_their_end_point(tmp_path, monkeypatch):
    """A stability change (a fold) is drawn without a gap: each stretch ends on the first
    point of the next one."""
    result, _, lines = _diagram(tmp_path, monkeypatch, param_min=0.1, param_max=200)
    assert 'LP' in [p['type'] for p in result['bifurcation_points']]
    assert any(np.allclose(a[-1], b[0]) for a, b in zip(lines, lines[1:]))


def test_a_stable_branch_nearing_a_fold_past_the_edge_is_followed_past_it():
    """min |Re eigenvalue| falling like sqrt(distance to a fold) just past the edge widens the
    run; one that stays away from 0, or whose zero lies past the cap, does not."""
    from dynalyst.analysis.bifurcation_auto import _zero_ahead
    dist = np.linspace(0.08, 0.0, 8)                 # the last points, the edge at 0
    assert _zero_ahead(dist, np.sqrt(dist + 0.05), cap=1.0)      # a fold 0.05 past the edge
    assert _zero_ahead(dist, dist + 0.05, cap=1.0)               # a Hopf point 0.05 past it
    assert not _zero_ahead(dist, np.full(8, 0.7), cap=1.0)       # no trend
    assert not _zero_ahead(dist, np.sqrt(dist + 5.0), cap=1.0)   # the fold lies past the cap


def test_the_second_window_is_capped_and_not_cut_at_log10_zero():
    from dynalyst.analysis.bifurcation_auto import _widened_window
    assert _widened_window(0.0, 3.0, nonneg=True, log=True) == (-2.0, 5.0)     # 2 decades, below p = 1
    assert _widened_window(-3.0, 3.0, nonneg=True, log=True) == (-5.0, 5.0)
    assert _widened_window(0.05, 20.0, nonneg=True, log=False) == (0.0, 39.95)  # a rate stays >= 0
    assert _widened_window(1.0, 2.0, nonneg=False, log=False) == (0.0, 3.0)


def test_a_stalled_cycle_branch_gets_no_end_note():
    from dynalyst.analysis.bifurcation_auto import _cycle_end
    end = {"point": 500, "type": "EP", "nmx": 500, "stalled": True}
    assert _cycle_end(end, None, 0, -0.613, (-3.0, 3.0), "log10_stress") == {}
    # not stalled: the same end is still reported as the step limit
    assert _cycle_end({**end, "stalled": False}, None, 0, -0.613, (-3.0, 3.0),
                      "log10_stress")["branch_end"] == "step_limit"
