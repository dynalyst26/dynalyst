"""Notebook helper: send a query to an agent and display, inline, every plot
and table produced during the call.

Formerly agent/ask_updated.py, which did os.chdir('/E-drive/...') and only
knew one agent. Output files are found by comparing snapshots of
config.WORKDIR (LHS / AUTO pipeline) and config.PLOTS_DIR (research tools) taken
before and after the call
rather than by parsing the agent's own paraphrased text for a path
(unreliable, since gpt-4o-mini doesn't always repeat exact paths verbatim).
"""
import contextlib
import glob
import html as _html
import io
import os
import re
import time
import warnings
from pathlib import Path

import pandas as pd
from IPython.display import HTML, Image, Markdown, display

from dynalyst import config
from dynalyst.regime import plot_registry
from dynalyst.report import save_report  # noqa: F401  (the last answer as HTML + PDF)

AGENTS = ("unified", "research")
LAST_RUN = None  # the unified agent's last RunRecord (plan, steps, follow_ups, ...)

# Math in an answer as \( .. \) and \[ .. \] (the model's habit) is rendered by Jupyter but
# not by VS Code's notebook viewer, which reads only $ .. $ and $$ .. $$ (both read those)
_DISPLAY_MATH = re.compile(r"\\\[(.+?)\\\]", re.S)
_INLINE_MATH = re.compile(r"\\\((.+?)\\\)", re.S)


def markdown_math(text: str) -> str:
    """An answer with its math delimiters written as $ .. $ / $$ .. $$, outside code."""
    parts = re.split(r"(```.*?```|`[^`\n]*`)", text or "", flags=re.S)
    for i in range(0, len(parts), 2):          # even parts are outside code
        p = _DISPLAY_MATH.sub(lambda m: "\n$$\n" + m.group(1).strip() + "\n$$\n", parts[i])
        parts[i] = _INLINE_MATH.sub(lambda m: "$" + m.group(1).strip() + "$", p)
    return "".join(parts)


_IMAGE_LINK = re.compile(r"!\[(.*?)\]\((.+?\.(?:png|jpe?g|gif))\)", re.I)  # paths may hold spaces or brackets
_SHOWN = set()        # the plots the last answer already displayed


def _same_file(path) -> str:
    return os.path.normcase(os.path.abspath(path))


def show_answer(text):
    """An answer with its plots displayed where they stand. A Markdown image link is read relative
    to the notebook's folder, and viewers differ on what they load, so it can show as a broken
    image: the file itself is displayed instead, or a line says it is missing."""
    _SHOWN.clear()
    parts = _IMAGE_LINK.split(text or "")
    for i in range(0, len(parts), 3):
        if parts[i].strip():
            display(Markdown(markdown_math(parts[i])))
        if i + 2 < len(parts):
            path = Path(parts[i + 2])
            path = path if path.is_absolute() else config.PROJECT_ROOT / path
            if _same_file(path) in _SHOWN:
                continue
            if path.is_file():
                show_plot(path)
                _SHOWN.add(_same_file(path))
            else:
                display(Markdown(f"*(plot not found: {parts[i + 2]})*"))


def show_plot(png) -> None:
    """The PNG inline, and a link to its interactive twin (<name>.html, written next to every PNG)
    when there is one. The page opens in its own tab and loads plotly.js from its own folder, so it
    works offline; drawn inside the notebook, plotly.js would have to come from a CDN."""
    display(Image(filename=str(png)))
    html = Path(png).with_suffix(".html")
    if html.is_file():
        try:
            href = os.path.relpath(html, os.getcwd()).replace(os.sep, "/")
        except ValueError:          # another drive: no relative path
            href = html.as_posix()
        display(HTML(f'<a href="{href}" target="_blank">Open the interactive version</a> '
                     f'<span style="color:#888">(zoom, pan, hover; {html.name})</span>'))


def show_figure(fig):
    """An interactive Plotly figure as HTML, plotly.js loaded from its CDN. fig.show() sends a Plotly
    mime type that only some front ends can draw: without a renderer the figure stays blank."""
    display(HTML(fig.to_html(include_plotlyjs="cdn", full_html=False)))


class Answer(str):
    """The answer text, returned by ask() for code that uses it. It is already shown above the
    cell's end, so Jupyter does not print it a second time as a quoted string."""

    def _ipython_display_(self):
        pass


# Notebook display: the answer, its plots and tables only. show_steps() prints every agent
# step and tool call under the prompt as before; the full record of every run is saved
# in outputs/runs either way.
SHOW_STEPS = False


def show_steps(on=True):
    """Show (True) or hide (False) the agent's steps and tool calls under each prompt."""
    global SHOW_STEPS
    SHOW_STEPS = bool(on)
    print("Agent steps and tool calls will be " + ("shown." if SHOW_STEPS else "hidden."))


_ACCENT = "#6366f1"


def _section(title):
    """A small heading that groups one part of the output (Answer, Figures, Tables)."""
    display(HTML(f'<div style="margin:14px 0 6px;font-weight:600;font-size:13px;color:{_ACCENT};'
                 f'border-bottom:1px solid rgba(99,102,241,.35);padding-bottom:2px">{title}</div>'))


def _prompt_card(label, text):
    """The prompt (or reply) at the top of its output, so every answer says what it answers."""
    display(HTML(f'<div style="border-left:4px solid {_ACCENT};background:rgba(99,102,241,.08);'
                 f'padding:8px 12px;border-radius:6px;margin:2px 0 6px">'
                 f'<div style="font-size:11px;letter-spacing:.06em;text-transform:uppercase;'
                 f'color:{_ACCENT};font-weight:600">{_html.escape(label)}</div>'
                 f'<div style="white-space:pre-wrap">{_html.escape(str(text))}</div></div>'))


def _status(text):
    return HTML(f'<div style="color:#888;font-size:12px;margin:2px 0">{_html.escape(text)}</div>')


@contextlib.contextmanager
def _libraries_quiet():
    """Library messages that bypass stdout and stderr: logging handlers made before the run
    (JAX's CPU fallback, Hugging Face's download notes) and progress bars drawn as widgets
    (the knowledge-base model's "Loading weights"). Errors still show."""
    import logging
    before = logging.root.manager.disable
    env_before = {k: os.environ.get(k) for k in ("TQDM_DISABLE", "HF_HUB_DISABLE_PROGRESS_BARS")}
    logging.disable(logging.WARNING)
    os.environ["TQDM_DISABLE"] = "1"
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    hf_bars = None
    try:
        from huggingface_hub.utils import (are_progress_bars_disabled,
                                           disable_progress_bars, enable_progress_bars)
        hf_bars = not are_progress_bars_disabled()
        disable_progress_bars()
    except Exception:
        pass
    tf_bars = None
    try:
        from transformers.utils import logging as tf_logging
        tf_bars = tf_logging.is_progress_bar_enabled()
        tf_logging.disable_progress_bar()
    except Exception:
        pass
    try:
        yield
    finally:
        logging.disable(before)
        if tf_bars:
            try:
                tf_logging.enable_progress_bar()
            except Exception:
                pass
        for k, v in env_before.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if hf_bars:
            try:
                enable_progress_bars()
            except Exception:
                pass


@contextlib.contextmanager
def steps_hidden():
    """Hold back what a run prints (step log, library warnings, progress bars) unless
    show_steps() is on. The agent itself is unchanged. If the run fails, its last lines
    are shown with the error."""
    global LAST_LOG, LAST_WARNINGS
    if SHOW_STEPS:
        LAST_LOG, LAST_WARNINGS = "", []
        yield
        return
    buf = io.StringIO()
    t0 = time.time()
    line = display(_status("Working on it... (steps hidden; show_steps() shows them)"),
                   display_id=True)
    caught = []
    try:
        with warnings.catch_warnings(record=True) as caught, contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(buf), _libraries_quiet():
            warnings.simplefilter("always")
            yield
    except BaseException:
        tail = buf.getvalue().strip().splitlines()[-40:]
        if tail:
            print("Last lines before the error:\n" + "\n".join(tail))
        raise
    finally:
        LAST_LOG = buf.getvalue()
        LAST_WARNINGS = _group_warnings(caught or [])
    done = f"Done in {time.time() - t0:.0f} s. Full record of every step: outputs/runs/"
    if line is not None:
        line.update(_status(done))
    else:
        display(_status(done))


LAST_LOG = ""          # what the last run printed (steps, tool calls), shown folded
LAST_WARNINGS = []     # the last run's Python warnings, grouped

# warnings that can change a number, and what each means; anything else is routine
_WARNINGS_THAT_MATTER = [
    (r"not making good progress|did not converge|failed to converge|maximum number of",
     "a root finder or continuation step stopped early: a steady state or point may be missing"),
    (r"excess work|integration|ODEintWarning|step size",
     "the ODE integrator struggled: a simulation may be cut short"),
    (r"ill-conditioned|singular matrix|LinAlgWarning",
     "a nearly singular matrix: expected exactly at a fold or branch point, elsewhere lower precision"),
]


def _group_warnings(caught):
    """[{kind, message, count, matters, meaning}] from recorded warnings, one row per kind
    and first line of message. The 0/0 at a start with a species at exactly 0 (in code
    sympy generated) is routine: that start is skipped."""
    groups = {}
    for w in caught:
        msg = str(w.message).strip().splitlines()[0][:160] if str(w.message).strip() else ""
        cat = getattr(w.category, "__name__", "Warning")
        key = (cat, msg)
        g = groups.setdefault(key, {"kind": cat, "message": msg, "count": 0,
                                    "matters": False, "meaning": "routine (does not affect the results)"})
        g["count"] += 1
        if cat in ("DeprecationWarning", "FutureWarning", "PendingDeprecationWarning", "UserWarning"):
            continue
        generated = "lambdifygenerated" in str(getattr(w, "filename", "")) or \
            str(getattr(w, "filename", "")) in ("<string>", "")
        if cat == "RuntimeWarning" and generated:
            g["meaning"] = "routine: a starting guess with a species at 0 gave 0/0 and was skipped"
            continue
        for pat, meaning in _WARNINGS_THAT_MATTER:
            if re.search(pat, msg, re.I):
                g["matters"], g["meaning"] = True, meaning
                break
        else:
            if cat == "RuntimeWarning" and re.search(r"invalid value|divide by zero|overflow", msg):
                g["matters"], g["meaning"] = True, ("a NaN or infinity inside a calculation: a value "
                                                    "at that state may be wrong or missing")
    return sorted(groups.values(), key=lambda g: (not g["matters"], -g["count"]))


def _show_warnings():
    """One line for the run's warnings; the ones that can change a number in an amber box;
    all of them in a folded table."""
    ws = LAST_WARNINGS
    if not ws:
        return
    n = sum(g["count"] for g in ws)
    bad = [g for g in ws if g["matters"]]
    line = (f"{n} warning{'s' if n != 1 else ''} of {len(ws)} kind{'s' if len(ws) != 1 else ''} "
            "while this ran; " + (f"{len(bad)} kind(s) can affect a number (below)." if bad else
                                  "none of them affects the results."))
    rows = "".join(f"<tr><td>{g['count']}</td><td>{_html.escape(g['kind'])}</td>"
                   f"<td>{_html.escape(g['message'])}</td><td>{_html.escape(g['meaning'])}</td></tr>"
                   for g in ws)
    display(HTML(f'<div style="color:#666;font-size:12px;margin:6px 0 2px">{_html.escape(line)}</div>'))
    for g in bad:
        display(HTML('<div style="border-left:4px solid #f59e0b;background:rgba(245,158,11,.10);'
                     'padding:6px 10px;border-radius:6px;margin:4px 0;font-size:12px">'
                     f'<b>{_html.escape(g["message"])}</b> ({g["count"]}x): {_html.escape(g["meaning"])}'
                     '</div>'))
    display(HTML('<details style="font-size:12px;margin:2px 0"><summary>All warnings</summary>'
                 '<table><tr><th>n</th><th>kind</th><th>message</th><th>does it matter?</th></tr>'
                 f'{rows}</table></details>'))


_CHECK_WORD = {True: "re-checked", False: "re-check FAILED", None: "not re-checked"}


def key_results(run) -> list:
    """[{result, value, check}] from a run's tool results: the special points each diagram found
    and the reviewer's re-check of each (a fold solved from the fold equations; a branch or Hopf
    point from its eigenvalues), and the coexistence windows. "loose test only" marks a Hopf
    check, which tests eigenvalues and does not solve for the point."""
    import json as _json
    rows = []
    for st in getattr(run, "steps", None) or []:
        try:
            data = _json.loads(st.get("output") or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        checks = {}
        for c in ((st.get("reviewer") or {}).get("checks") or []):
            if str(c.get("check", "")).startswith("verify_"):
                m = re.search(r"=\s*([-+0-9.eE]+)", c.get("detail") or "")
                if m:
                    checks[(c["check"][7:], round(float(m.group(1)), 3))] = c
        param = data.get("swept_parameter")
        for pt in data.get("bifurcation_points") or []:
            if not param or param not in pt:
                continue
            v = float(pt[param])
            c = checks.get((pt.get("type"), round(float(f"{v:.6g}"), 3)))
            word = _CHECK_WORD[None] if c is None else _CHECK_WORD[bool(c.get("passed"))]
            if c is not None and c.get("passed") and pt.get("type") == "HB":
                word = "loose test only"
            name = {"LP": "fold (LP)", "BP": "branch point (BP)", "HB": "Hopf point (HB)"}.get(
                pt.get("type"), pt.get("type"))
            rows.append({"result": f"{name} in {param}", "value": f"{v:.6g}", "check": word})
        for w in data.get("coexisting_stable_states") or []:
            # a log10 run's window: from/to are log10 values, <param>_from/_to the actual ones
            lo, hi = w.get(f"{param}_from", w["from"]), w.get(f"{param}_to", w["to"])
            rows.append({"result": f"{w.get('stable_states', 2)} stable states coexist ({param})",
                         "value": f"{lo:.6g} to {hi:.6g}",
                         "check": "from the branches, states solved"})
    seen, out = set(), []
    for r in rows:
        k = (r["result"], r["value"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def _show_key_results(run):
    rows = key_results(run)
    if not rows:
        return
    _section("Key results")
    body = "".join(f"<tr><td style='text-align:left'>{_html.escape(r['result'])}</td>"
                   f"<td style='text-align:left'>{_html.escape(r['value'])}</td>"
                   f"<td style='text-align:left'>{_html.escape(r['check'])}</td></tr>" for r in rows[:20])
    display(HTML("<table><tr><th style='text-align:left'>result</th><th style='text-align:left'>"
                 "value</th><th style='text-align:left'>reviewer</th></tr>" + body + "</table>"))


def _show_details():
    """The run's step log, folded: nothing is hidden, only collapsed."""
    if SHOW_STEPS or not LAST_LOG.strip():
        return
    display(HTML('<details style="font-size:12px;margin:6px 0"><summary>Show details (every '
                 'step and tool call)</summary><pre style="white-space:pre-wrap;max-height:480px;'
                 f'overflow:auto">{_html.escape(LAST_LOG[-200000:])}</pre></details>'))


def _invoke(agent, query, history, verbose, approval="ask"):
    if agent == "unified":
        global LAST_RUN
        from dynalyst.agents.unified_agent import run as agent_run
        # approval="ask": a person is working in the notebook, so the run may pause and
        # ask before AUTO; "auto" sends the prompt as the evaluation scripts did
        with steps_hidden():
            LAST_RUN = agent_run(query, conversation_history=history, verbose=verbose,
                                 approval=approval)
        _section("Answer")
        show_answer(LAST_RUN.final_answer)
        if getattr(LAST_RUN, "awaiting_approval", False):
            display(HTML('<div style="border-left:4px solid #6366f1;padding:6px 10px;margin:6px 0;'
                         'font-size:13px">Dynalyst is waiting for your answer: run '
                         '<code>reply("yes")</code> (or another reply) in the next cell to '
                         'continue.</div>'))
        _show_key_results(LAST_RUN)
        return LAST_RUN.final_answer
    elif agent == "research":
        from dynalyst.agents.research_agent import ask as agent_ask
    else:
        raise ValueError(f"agent must be one of {AGENTS}, got {agent!r}")
    with steps_hidden():
        answer = agent_ask(query, conversation_history=history, verbose=verbose)
    _section("Answer")
    show_answer(answer)
    return answer


_TABLE_ROWS = 15


def _show_table(df, path):
    """A table with its file name and size; long tables show their first rows only."""
    try:
        where = os.path.relpath(path, os.getcwd()).replace(os.sep, "/")
    except ValueError:
        where = Path(path).as_posix()
    shown = f"first {_TABLE_ROWS} of {len(df)} rows" if len(df) > _TABLE_ROWS else f"{len(df)} rows"
    display(HTML(f'<div style="font-size:12px;margin:8px 0 2px"><b>{_html.escape(Path(path).name)}</b>'
                 f' <span style="color:#888">({shown}; full file: {_html.escape(where)})</span></div>'))
    display(df.head(_TABLE_ROWS))


HISTORY = []           # this conversation's turns, passed to the agent (as the CLI does)
_HISTORY_TURNS = 20


def new_chat():
    """A fresh session: cached agents, the conversation history, AND the session's facts
    (outputs/session_state.json) are cleared, as the chat window's Clear button does. Before,
    the notebooks' new_chat() kept the facts, and a prompt could be answered from the
    previous prompt's results."""
    from dynalyst.agents.unified_agent import reset_agents
    from dynalyst.orchestration.state import SessionState
    reset_agents()
    HISTORY.clear()
    try:
        SessionState().clear()
    except Exception:
        pass
    _SHOWN.clear()


def ask_auto(query):
    """The prompt as the evaluation scripts sent it: no pause before AUTO-07p."""
    return ask(query, approval="auto")


_REPLY_KINDS = {"candidates": "parameter", "cycles": "cycles", "widen": "widen",
                "budget_wait": "limit", "crnt_wait": "crnt", "stochastic_wait": "wait"}


def _open_question():
    """The kind of question Dynalyst is waiting on ('parameter', 'cycles', 'widen', 'limit',
    'crnt', 'wait'), or None."""
    from dynalyst.agents import unified_agent
    for a in unified_agent._AGENTS.values():
        p = a.state["pending_approval"]
        if p:
            return "parameter" if p.get("candidates") else _REPLY_KINDS.get(p.get("kind"), p.get("kind"))
    return None


def reply(text=None, **answers):
    """Answer the question Dynalyst asked, if it asked one; otherwise nothing is sent.
    reply("yes") answers whatever was asked. With keywords, one cell can hold the answer to
    each kind of question and sends only the one that was asked:
        reply(parameter="yes", cycles="no")
    kinds: parameter (which continuation parameter), cycles (follow limit cycles?), widen (a
    wider range?), limit (go past the analysis limit?), crnt, wait (a long run)."""
    kind = _open_question()
    if kind is None:
        print("No open question from Dynalyst in this run: nothing sent.")
        return None
    if not answers:
        return ask(str("yes" if text is None else text), label=f"Your reply ({kind})")
    # each answer is used once, in the order Dynalyst asks (a parameter question, then after
    # that run a question about limit cycles, say)
    left, result = dict(answers), None
    while kind is not None and kind in left:
        result = ask(str(left.pop(kind)), label=f"Your reply ({kind})")
        kind = _open_question()
    if kind is not None and result is None:
        print(f"Dynalyst asked about '{kind}', which this cell has no answer for "
              f"(it answers: {', '.join(answers)}). Nothing sent; reply('...') answers it.")
    return result


def ask(query, show_csv=True, show_xlsx=True, agent="unified", history=None, verbose=True,
        approval="ask", label="Prompt"):
    """Send a natural-language query to an agent and display inline
    whatever plot(s)/CSV(s)/Excel file(s) actually got written during this
    call, PLUS any interactive Plotly figure(s) pushed to plot_registry
    during this call (e.g. by categorized_lhs_scan's
    plot_categorized_interactive) -- those never touch disk, so they can't
    be found by the file snapshot below and have to be popped from the
    registry explicitly.

    agent: "unified" (default) -- the agent: orchestrator, teams,
    sub-agents, execution guard and final check over every capability. The
    older single-purpose agent stays available as "research" (RAG + analysis
    tools). history is passed to the agent as conversation_history; by default the
    conversation so far (new_chat() starts a new one), so a follow-up question sees the
    earlier answers.
    Returns the answer text.
    A person is working here, so the unified agent may pause before an AUTO-07p
    run with no named parameter and ask which candidate to run.
    """
    # omnipath_network_check writes its network plot and Excel report outside PLOTS_DIR
    # and the LHS scans write their plots, summary and Excel files under lhs
    roots = [str(config.WORKDIR), str(config.PLOTS_DIR), str(config.OUTPUT_DIR / "omnipath"),
             str(config.OUTPUT_DIR / "lhs")]
    exts = ('png', 'csv', 'xlsx')

    def _snapshot():
        """{path: (mtime_ns, size)} of every output file now on disk."""
        files = {}
        for root in roots:
            for ext in exts:
                for f in glob.glob(os.path.join(root, '**', f'*.{ext}'), recursive=True):
                    try:
                        st = os.stat(f)
                    except OSError:
                        continue
                    files[os.path.abspath(f)] = (st.st_mtime_ns, st.st_size)
        return files

    # files new or rewritten during this call: compared with a snapshot taken before
    # it, not with the clock (a mounted disk's clock, or a coarse timestamp, can differ)
    _prompt_card(label, query)
    before = _snapshot()
    use_history = HISTORY[-_HISTORY_TURNS:] if history is None else history
    result = _invoke(agent, query, list(use_history), verbose, approval)
    after = _snapshot()
    changed = [f for f, sig in after.items() if before.get(f) != sig]
    if history is None and isinstance(result, str):
        HISTORY.extend([{"role": "user", "content": query}, {"role": "assistant", "content": result}])
    # only the files THIS run's results name: a file another tool rewrote during the call (a
    # hash-named plot of an earlier question) is not this answer's
    named = _named_in_run(agent)
    if named is not None:
        changed = [f for f in changed if _named(f, named, roots)]

    def _new_files(ext):
        return sorted((f for f in changed if f.lower().endswith(f'.{ext}')),
                      key=lambda f: after[f][0])

    # what the answer did not already show, grouped: figures, then tables
    pngs = [png for png in _new_files('png') if _same_file(png) not in _SHOWN]
    # Interactive Plotly figures (categorized or combined) never get written to disk --
    # pop_all() clears the registry so a figure from THIS call never bleeds into the next
    figs = plot_registry.pop_all()
    if pngs or figs:
        _section("Figures")
        for png in pngs:
            show_plot(png)
        for fig in figs:
            show_figure(fig)

    tables = (_new_files('csv') if show_csv else []) + (_new_files('xlsx') if show_xlsx else [])
    if tables:
        _section("Tables")
        for path in tables:
            # categorize_lhs.py writes one .xlsx per bifurcation category; read_excel needs
            # openpyxl, same as writing them did
            df = pd.read_csv(path) if path.lower().endswith('.csv') else pd.read_excel(path)
            _show_table(df, path)

    _show_warnings()
    _show_details()
    return Answer(result) if isinstance(result, str) else result


def _named_in_run(agent):
    """The text of the last run's tool results and answer (where its files are named), or
    None when there is no run record to go by."""
    if agent != "unified" or LAST_RUN is None:
        return None
    parts = [LAST_RUN.final_answer or ""]
    for st in LAST_RUN.steps or []:
        parts.append(str(st.get("output") or ""))
    return "\n".join(parts).replace("\\", "/")


# folders that hold one subfolder per run (jacobian_network/<model>_<time>/network_state1.png)
_PER_RUN_PARENTS = {"jacobian_network", "stochastic"}


def _named(path, text, roots=()) -> bool:
    """A file the text names. A file straight in an output folder has a name of its own (model and
    hash) and counts by that name. A file inside a run's folder has a name every run shares
    (network_state1.png, sample_000/...) and counts only when that run's folder is named:
    another kernel's run writing the same file name at the same time is not this answer's."""
    p = os.path.abspath(path)
    root = next((r for r in map(os.path.abspath, roots) if p.startswith(r + os.sep)), None)
    if root is None:
        return Path(p).name in text
    folders = [f for f in Path(p).relative_to(root).parts[:-1] if f not in _PER_RUN_PARENTS]
    return (folders[0] if folders else Path(p).name) in text
