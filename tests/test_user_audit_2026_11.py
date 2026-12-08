"""Regression tests for the external audit of November 2026 (bugs 1-17 of "Dynalyst audit:
corrections, bugs and claim verdicts"). The Markevich 2004 model is typed in from its rate
laws, so these tests need neither an SBML file nor AUTO-07p."""
import json

import numpy as np
import pytest

SPECIES = ["M", "Mp", "Mpp"]
_D = "(1 + M/Km1 + Mp/Km2)"
_P = "(1 + Mpp/Km3 + Mp/Km4 + M/Km5)"
_V1, _V2 = f"k1cat*MAPKK*M/Km1/{_D}", f"k2cat*MAPKK*Mp/Km2/{_D}"
_V3, _V4 = f"k3cat*MKP3*Mpp/Km3/{_P}", f"k4cat*MKP3*Mp/Km4/{_P}"
ODES = {"M": f"-({_V1}) + ({_V4})", "Mp": f"({_V1}) - ({_V2}) + ({_V3}) - ({_V4})",
        "Mpp": f"({_V2}) - ({_V3})"}
PARAMS = dict(k1cat=0.01, Km1=50.0, k2cat=15.0, Km2=500.0, k3cat=0.084, Km3=22.0,
              k4cat=0.06, Km4=18.0, Km5=78.0, MAPKK=50.0, MKP3=100.0)
ICS = dict(M=500.0, Mp=0.0, Mpp=0.0)
ARGS = dict(species=SPECIES, odes=ODES, parameters=PARAMS, initial_conditions=ICS)


def _reduced():
    from dynalyst.analysis.model_classifier import load_any_model
    from dynalyst.analysis.conservation_parameters import expose_totals
    from dynalyst.analysis.steady_states import conservation_reduce
    m = expose_totals(load_any_model(None, SPECIES, ODES, PARAMS, ICS)[0])
    return conservation_reduce(m)


def _branch(red, xs, guess):
    from scipy.optimize import fsolve
    from dynalyst.analysis.steady_states import _lambdify_model
    rhs, _ = _lambdify_model(red)
    names = red["param_names"]
    out = []
    for x in xs:
        vec = [x if q == "MAPKK" else red["param_defaults"][q] for q in names]
        guess = fsolve(lambda y: np.asarray(rhs(*y, *vec), float), guess)
        out.append(guess.copy())
    return np.array(out)


# bug 1: the reviewer re-checks a fold at the total it was computed at
def test_reviewer_keeps_a_changed_conserved_total():
    from dynalyst.orchestration.reviewer import Reviewer
    M, Mp = 48.29530921482, 9.452135938174      # the lower fold at total MAPK = 300
    pt = {"type": "LP", "MAPKK": 49.21262779097, "full_state": {"M": M, "Mp": Mp, "Mpp": 300 - M - Mp}}
    data = {"swept_parameter": "MAPKK", "bifurcation_points": [pt], "range_coverage": {},
            "fixed_parameters": {**PARAMS, "total_M": 300.0}}
    checks = {c.name: c for c in Reviewer()._review_run_bifurcation_analysis(ARGS, data, "")}
    assert checks["verify_LP"].passed, checks["verify_LP"].detail


# bug 2: copies of one branch are one state; a gap the continuation skipped is bridged
def test_duplicate_branches_are_not_two_stable_states():
    from dynalyst.analysis.bifurcation_auto import _state_polisher
    from dynalyst.regime.taxonomy import max_coexisting_stable
    red = _reduced()
    xa, xb = np.geomspace(0.05, 30, 9), np.geomspace(0.07, 29, 7)
    curves = [(xa, _branch(red, xa, [499, 0.5]), np.ones(9)),
              (xb, _branch(red, xb, [499, 0.5]), np.ones(7))]
    pol = _state_polisher(red, "MAPKK", dict(red["param_defaults"]), red["state_names"])
    assert max_coexisting_stable(curves, state_tol=1e-3, polish=pol)[0] == 1


def test_a_skipped_stretch_is_not_a_monostable_gap():
    from dynalyst.analysis.bifurcation_auto import _coexistence, _state_polisher
    red = _reduced()
    xl, xh = np.linspace(1, 57, 40), np.linspace(39.5, 100, 40)
    yl, yh = _branch(red, xl, [499, 0.5]), _branch(red, xh, [20, 10])
    a, b = xh <= 45, xh >= 48
    curves = [(xl, yl, np.ones(40)), (xh[a], yh[a], np.ones(a.sum())), (xh[b], yh[b], np.ones(b.sum()))]
    pol = _state_polisher(red, "MAPKK", dict(red["param_defaults"]), red["state_names"])
    out = _coexistence(curves, [], "MAPKK", (1, 100), state_tol=1e-3, polish=pol)
    assert len(out["coexisting_stable_states"]) == 1
    assert "bridged" in out["coexisting_note"]


def test_an_s_shaped_branch_is_not_reported_as_no_bistability():
    from dynalyst.regime.taxonomy import classify_diagram
    x = np.r_[np.linspace(0, 2, 20), np.linspace(2, 1, 10), np.linspace(1, 3, 20)]
    y = np.arange(x.size, dtype=float)
    c = classify_diagram(["LP", "LP"], [(x, y, np.zeros(x.size))])
    assert c["evidence"].get("s_shaped") and "NOT a finding" in c["evidence"]["note"]


# bug 3: "yes" runs the parameter the question names
def test_yes_runs_the_agents_pick():
    from dynalyst.orchestration import approval
    res = {"candidates": [{"parameter": "J4_V5", "range": [1, 2], "expected": "HB", "reason": "a"},
                          {"parameter": "J0_Ki", "range": [1, 40], "expected": "HB", "reason": "b"}]}
    res = approval.pick_first(res, "J0_Ki")
    assert res["candidates"][0]["parameter"] == "J0_Ki"
    assert approval.parse("yes", res["candidates"]) == ("approve", 0)
    assert "candidate 1 (**J0_Ki**)" in approval.message("m", "run_bifurcation_analysis", res, "J0_Ki")
    res2 = approval.pick_first({"candidates": []}, "Km1", {"param_min": 1, "param_max": 10})
    assert res2["candidates"][0]["parameter"] == "Km1"


def test_a_prefixed_or_short_name_counts_as_named():
    from dynalyst.orchestration import approval
    assert approval._suffix_named("above what value of the feedback constant Ki do",
                                  "J0_Ki", ["J0_Ki", "J4_V5"])
    assert approval.name_ends("dx/dt = p + x - x^3 as p varies between -1 and 1", "p")
    assert approval.name_ends("for which values of r do a low and a high state coexist", "r")
    assert not approval.name_ends("Draw a bifurcation diagram", "a")


# bug 5: a point with no zero eigenvalue is not a branch point
def test_branch_point_check_rejects_a_stiff_ordinary_point():
    from scipy.optimize import fsolve
    from dynalyst.orchestration.reviewer import Reviewer
    from dynalyst.analysis.steady_states import _lambdify_model
    R = Reviewer()
    m = R._model(None, SPECIES, ODES, PARAMS, ICS)
    rhs, _ = _lambdify_model(m)
    vec = [310.35 if p == "MAPKK" else PARAMS[p] for p in m["param_names"]]
    y = fsolve(lambda z: np.asarray(rhs(z[0], z[1], 500 - z[0] - z[1], *vec), float)[:2], [5, 10])
    state = {"M": y[0], "Mp": y[1], "Mpp": 500 - y[0] - y[1]}
    assert not R._verify_point(m, "MAPKK", 310.35, state, "BP").passed
    m2 = R._model(None, ["x", "y"], {"x": "r*x - x**2", "y": "-y"}, {"r": 0.5}, {"x": 0.1, "y": 0})
    assert R._verify_point(m2, "r", 0.0, {"x": 0.0, "y": 0.0}, "BP").passed


# bug 8: a taken model-file name becomes <name>_v2, the old file untouched
def test_a_taken_model_name_is_versioned(tmp_path, monkeypatch):
    from dynalyst import config
    from dynalyst.orchestration import safety
    monkeypatch.setattr(config, "LOCAL_SBML_MODELS_DIR", tmp_path)
    (tmp_path / "variant.xml").write_text("<sbml/>")
    args, note = safety.versioned("odes_to_sbml", {"model_name": "variant", "odes": {"x": "-x"}})
    assert args["model_name"] == "variant_v2" and "variant_v2.xml" in note
    args, note = safety.versioned("odes_to_sbml", {"model_name": "fresh"})
    assert args["model_name"] == "fresh" and note is None


# bug 9: a conserved total is accepted by the steady-state search
def test_steady_states_accept_a_conserved_total():
    from dynalyst.analysis.steady_states import find_steady_states
    out = json.loads(find_steady_states(**ARGS, fixed_params={"total_M": 300, "MAPKK": 55}))
    assert not out.get("error")
    assert all(abs(sum(s["state"].values()) - 300) < 1e-6 for s in out["steady_states"])


# bug 10: the branch file holds the range it is named for
def test_branch_csv_is_clipped_to_the_range(tmp_path):
    import csv
    from dynalyst.analysis.bifurcation_auto import _write_branch_csv
    rows = [{"branch": 1, "MAPKK": v, "M": 1.0} for v in (-0.02, 100, 125, 150, 170)]
    p = tmp_path / "b.csv"
    _write_branch_csv(p, rows, [], "MAPKK", (100, 150))
    got = [float(r["MAPKK"]) for r in csv.DictReader(open(p))]
    assert got == [100.0, 125.0, 150.0]
    _write_branch_csv(p, [{"branch": 1, "log10_k": 0.5}], [], "log10_k", (0, 1))
    assert abs(float(next(csv.DictReader(open(p)))["k"]) - 10 ** 0.5) < 1e-9


# bug 15: the 0/0 warning of sympy-generated code is filtered
def test_generated_code_warning_is_filtered(recwarn):
    import warnings
    import dynalyst  # noqa: F401  (installs the filter)
    import sympy as sp
    x, n, K = sp.symbols("x n K")
    f = sp.lambdify([x, n, K], sp.diff(x ** n / (K ** n + x ** n), x), "numpy")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        import dynalyst as _d  # re-apply the package's filters after simplefilter
        import importlib
        importlib.reload(_d)
        f(np.float64(0.0), np.float64(2.0), np.float64(1.0))
    assert not [w for w in caught if "encountered" in str(w.message)]


# bug 16: a value is never cut out of its sentence
def test_a_rewrite_with_a_hole_is_not_taken():
    from dynalyst.orchestration.final_check import holes, keeps_content
    assert holes("The collapse threshold is **h = **.") == 1
    assert holes("(x, y) = (, )") == 1
    assert holes("The fold is at 39.2460, and h = 0.16.") == 0
    assert not keeps_content("threshold h = 0.16 at N = 0.6.", "threshold h = **.", {"0.16"}, [])


# log10 cycle-branch ends get the parameter's own value (S9)
def test_cycle_branch_ends_get_actual_values():
    from dynalyst.analysis.bifurcation_auto import _add_actual_values
    r = _add_actual_values({"periodic_orbits": [{"branch_in_order": [{"from": 0.2617, "to": 1.0}]}]},
                           "J4_V5", "log10_J4_V5")
    seg = r["periodic_orbits"][0]["branch_in_order"][0]
    assert abs(seg["J4_V5_from"] - 1.82684) < 1e-4


# bug 13: a rate limit waits and retries instead of failing
def test_rate_limit_is_retried(monkeypatch):
    agent = pytest.importorskip("dynalyst.orchestration.agent")
    from dynalyst import config
    monkeypatch.setattr(config, "RATE_LIMIT_WAITS", (0, 0))
    monkeypatch.setattr(agent.time, "sleep", lambda s: None)

    class RateLimitError(Exception):
        status_code = 429

    class LLM:
        calls = 0

        def invoke(self, messages):
            LLM.calls += 1
            if LLM.calls < 3:
                raise RateLimitError("429 Too Many Requests")
            return "ok"
    assert agent._invoke(LLM(), []) == "ok" and LLM.calls == 3


# bugs 4 and 17: the notebook keeps the conversation, and new_chat() clears facts too
def test_notebook_history_and_new_chat(monkeypatch):
    pytest.importorskip("IPython")
    from dynalyst import notebook
    cleared = []
    monkeypatch.setattr("dynalyst.orchestration.state.SessionState.clear",
                        lambda self: cleared.append(True))
    notebook.HISTORY[:] = [{"role": "user", "content": "q"}]
    notebook.new_chat()
    assert notebook.HISTORY == [] and cleared


def test_reply_answers_only_the_question_asked(monkeypatch):
    pytest.importorskip("IPython")
    from dynalyst import notebook
    asked = iter(["parameter", "cycles", None])
    sent = []
    monkeypatch.setattr(notebook, "_open_question", lambda: next(asked))
    monkeypatch.setattr(notebook, "ask", lambda text, label="": sent.append((text, label)) or text)
    notebook.reply(parameter="yes", cycles="no")
    assert [s[0] for s in sent] == ["yes", "no"]


def test_warnings_are_grouped_and_rated():
    pytest.importorskip("IPython")
    import warnings
    from dynalyst import notebook
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for _ in range(3):
            warnings.warn("old API", DeprecationWarning)
        warnings.warn("The iteration is not making good progress", RuntimeWarning)
    g = notebook._group_warnings(caught)
    assert g[0]["matters"] and g[0]["count"] == 1
    assert any(x["count"] == 3 and not x["matters"] for x in g)


def test_key_results_show_a_log10_window_in_the_parameters_own_values():
    pytest.importorskip("IPython")
    from types import SimpleNamespace
    from dynalyst import notebook
    out = {"swept_parameter": "MAPKK", "coexisting_stable_states": [
        {"from": 1.5937956618, "to": 1.7587586777, "stable_states": 2,
         "MAPKK_from": 39.246, "MAPKK_to": 57.3798}]}
    rows = notebook.key_results(SimpleNamespace(steps=[{"output": json.dumps(out)}]))
    assert rows[0]["value"] == "39.246 to 57.3798"


def test_a_figure_counts_for_an_answer_only_when_its_own_run_folder_is_named(tmp_path):
    """Mac report item 2: network_state1.png is in every network run's folder, and every plot
    lies in plots/, so neither the file name nor the plots folder may admit another run's file."""
    from dynalyst.notebook import _named
    plots, lhs = tmp_path / "plots", tmp_path / "lhs"
    roots = [str(plots), str(lhs)]
    ours = plots / "jacobian_network" / "Markevich2004_20261201_101010" / "network_state1.png"
    other = plots / "jacobian_network" / "jce4_mutual_inhibition_20261201_101011" / "network_state1.png"
    text = ("network_plot: outputs/plots/jacobian_network/Markevich2004_20261201_101010/network_state1.png"
            " and outputs/plots/Markevich2004_series_ab12.png; scan in outputs/lhs/lhs_Markevich2004_caf2")
    assert _named(ours, text, roots) and not _named(other, text, roots)
    assert _named(plots / "Markevich2004_series_ab12.png", text, roots)
    assert not _named(plots / "jce4_series_ff00.png", text, roots)
    assert _named(lhs / "lhs_Markevich2004_caf2" / "sample_000" / "branch.png", text, roots)
    assert not _named(lhs / "lhs_jce1_9e9e" / "sample_000" / "branch.png", text, roots)


def test_a_one_variable_network_draws_its_self_regulation(tmp_path):
    """Mac report item 3: J_11 is the whole network of a one-variable model; it is drawn as a loop."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from dynalyst.analysis import jacobian_network as jn
    drawn = []
    real_close = plt.close
    plt.close = lambda fig=None: drawn.append(fig) or real_close(fig)
    try:
        jn._plot(["P"], [], {"P": -0.98}, "one variable", tmp_path / "n.png")
    finally:
        plt.close = real_close
    ax = drawn[0].axes[0]
    assert (tmp_path / "n.png").exists()
    # the name, the loop (an annotation with no text) and the value of J_11
    assert sorted(t.get_text() for t in ax.texts) == ["", "-0.98", "P"]


def test_yes_to_an_unscreened_pick_runs_it_with_the_tools_own_range():
    """Capability run D18: the agent picked Ki, which the eigenvalue screen did not list, so its
    candidate carried a description in place of a range and "yes" crashed with 'too many values
    to unpack'. Approving it names the parameter and leaves the range to the tool."""
    from dynalyst.orchestration import approval
    res = approval.pick_first({"candidates": [{"parameter": "J0_Ki", "range": [4.5, 35.44]}]}, "Ki")
    cand = res["candidates"][0]
    assert approval.directive(cand, "run_bifurcation_analysis") == "(Approved by the user: continue in Ki.)"
    args = approval.inject("run_bifurcation_analysis", {"model_name_or_path": "BIOMD0000000010"},
                           cand, {"param_name", "param_min", "param_max"})
    assert args["param_name"] == "Ki" and "param_min" not in args and "param_max" not in args
    # a screened candidate keeps its range
    screened = res["candidates"][1]
    assert "over [4.5, 35.44]" in approval.directive(screened, "run_bifurcation_analysis")
    assert approval.inject("run_bifurcation_analysis", {}, screened,
                           {"param_name", "param_min", "param_max"})["param_max"] == 35.44


def test_a_bare_local_name_is_matched_to_its_screened_parameter():
    """Capability run D18: the agent asked for Ki, the screen listed J0_Ki (the one reaction-local
    Ki). The model's alias table matches them, so "yes" runs J0_Ki over its screened range."""
    from dynalyst.orchestration import approval
    res = {"candidates": [{"parameter": "J4_V5", "range": [0.375, 2.74], "expected": "HB"},
                          {"parameter": "J0_Ki", "range": [4.5, 35.44], "expected": "HB"}]}
    out = approval.pick_first(res, "Ki", {"model_name_or_path": "BIOMD0000000010"})
    first = out["candidates"][0]
    assert first["parameter"] == "J0_Ki" and first["range"] == [4.5, 35.44] and first["agent_pick"]
    assert len(out["candidates"]) == 2                     # moved to the front, not added twice
    assert "continue in J0_Ki over [4.5, 35.44]" in approval.directive(first, "run_bifurcation_analysis")
    # a name the model does not have stays as the agent wrote it, with no range
    other = approval.pick_first(res, "nothing_like_this", {"model_name_or_path": "BIOMD0000000010"})
    assert other["candidates"][0]["parameter"] == "nothing_like_this"
