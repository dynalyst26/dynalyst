"""Run the capability prompts (A, D, M, R) with one language model and record what each cost.

    python scripts/run_capability_compare.py --label sol6 --model openai:openai/gpt-6-sol \
        --price-in 2 --price-out 10 --budget 18
    python scripts/run_capability_compare.py --label opus55 --model openai:anthropic/claude-opus-5.5 \
        --price-in 4 --price-out 20 --budget 30

Each prompt runs in a fresh session (a follow-up turn in the same conversation), the way the
notebooks run it: if Dynalyst asks a question, the reply the paper's run gave is sent (and "yes"
to the analysis limit), at most three replies per prompt. The run stops before the next prompt
once the estimated spend reaches --budget, so a model can never go far past it.

Writes outputs/compare/<label>/results.csv (one row per prompt: answer file, tokens, cost,
seconds, and empty columns pass / notes to fill in by hand against pass_if) and the answers as
outputs/compare/<label>/<id>.md. A rerun skips prompts already in results.csv, so a stopped run
can be continued. --core runs the 21 core prompts (together they cover every capability); --only A01,D11 a subset; --pilot 3 the
first three.
"""
import argparse
import csv
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FIELDS = ["id", "group", "capability", "turns", "replies_sent", "seconds", "input_tokens",
          "cached_tokens", "output_tokens", "cost_usd", "answer_file", "error", "pass", "notes",
          "pass_if"]


def _cost(tokens, p_in, p_out, p_cached):
    t_in = sum(t.get("input", 0) for t in tokens.values())
    t_c = sum(t.get("cached_input", 0) for t in tokens.values())
    t_out = sum(t.get("output", 0) for t in tokens.values())
    usd = ((t_in - t_c) * p_in + t_c * p_cached + t_out * p_out) / 1e6
    return t_in, t_c, t_out, usd


def _merge(total, tokens):
    for role, t in (tokens or {}).items():
        d = total.setdefault(role, {"input": 0, "cached_input": 0, "output": 0})
        for k in d:
            d[k] += t.get(k, 0) or 0


def _reply_for(agent, replies):
    """The answer to send to the question Dynalyst is waiting on, or None."""
    p = agent.state["pending_approval"]
    if not p:
        return None
    kind = "parameter" if p.get("candidates") else {"budget_wait": "limit"}.get(p.get("kind"), p.get("kind"))
    if kind == "limit":
        return "yes"
    return replies.get(kind, "yes")


def run_one(row, model):
    from dynalyst.orchestration.agent import Agent
    from dynalyst.orchestration.state import SessionState
    agent = Agent(model=model, approval="ask", verbose=False, save_records=True,
                  state=SessionState(persist=False))
    replies = dict(x.split("=", 1) for x in row["replies"].split(";") if "=" in x)
    turns = [row["prompt"]] + [t.strip() for t in row["follow_ups"].split("||") if t.strip()]
    history, tokens, answers, sent = [], {}, [], 0
    for turn in turns:
        msg = turn
        while True:
            rec = agent.run(msg, history)
            _merge(tokens, rec.tokens)
            history += [{"role": "user", "content": msg},
                        {"role": "assistant", "content": rec.final_answer or ""}]
            answers.append(f"### {msg}\n\n{rec.final_answer or '(no answer)'}\n")
            nxt = _reply_for(agent, replies)
            if nxt is None or sent >= 3:
                break
            msg, sent = nxt, sent + 1
    return tokens, answers, sent, len(turns)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="a name for this model's results, e.g. sol6")
    ap.add_argument("--model", required=True, help="Dynalyst model spec, e.g. openai:openai/gpt-6-sol")
    ap.add_argument("--price-in", type=float, required=True, help="USD per 1M input tokens")
    ap.add_argument("--price-out", type=float, required=True, help="USD per 1M output tokens")
    ap.add_argument("--price-cached", type=float, default=None, help="USD per 1M cached input tokens")
    ap.add_argument("--budget", type=float, required=True, help="stop once this many USD are spent")
    ap.add_argument("--prompts", default=str(ROOT / "notebooks" / "benchmarks" / "capability_prompts.csv"))
    ap.add_argument("--only", default="", help="comma-separated ids, e.g. A01,D11")
    ap.add_argument("--pilot", type=int, default=0, help="run only the first N prompts")
    ap.add_argument("--core", action="store_true", help="only the 21 core prompts, which together cover every capability")
    a = ap.parse_args()
    p_cached = a.price_in if a.price_cached is None else a.price_cached

    rows = list(csv.DictReader(open(a.prompts, encoding="utf-8")))
    if a.only:
        keep = {x.strip() for x in a.only.split(",")}
        rows = [r for r in rows if r["id"] in keep]
    if a.core:
        rows = [r for r in rows if r.get("core") == "yes"]
    if a.pilot:
        rows = rows[:a.pilot]

    out = ROOT / "outputs" / "compare" / a.label
    out.mkdir(parents=True, exist_ok=True)
    res_path = out / "results.csv"
    done = {}
    if res_path.exists():
        done = {r["id"]: r for r in csv.DictReader(open(res_path, encoding="utf-8"))}
    spent = sum(float(r.get("cost_usd") or 0) for r in done.values())

    for row in rows:
        if row["id"] in done:
            continue
        per = spent / len(done) if done else 0.0
        if spent + per > a.budget:     # the next prompt would likely go past the budget
            print(f"Budget reached (${spent:.2f} spent, about ${per:.2f} per prompt, budget "
                  f"${a.budget:.2f}); stopping before {row['id']}.")
            break
        print(f"[{a.label}] {row['id']}: {row['prompt'][:70]} ...", flush=True)
        t0, err = time.time(), ""
        try:
            tokens, answers, sent, nturns = run_one(row, a.model)
        except Exception as e:                     # one failed prompt must not stop the comparison
            tokens, answers, sent, nturns, err = {}, [], 0, 0, f"{type(e).__name__}: {e}"[:300]
        t_in, t_c, t_out, usd = _cost(tokens, a.price_in, a.price_out, p_cached)
        spent += usd
        md = out / f"{row['id']}.md"
        md.write_text(f"# {row['id']} ({a.label})\n\nPass if: {row['pass_if']}\n\n" + "\n".join(answers)
                      + (f"\n\nERROR: {err}\n" if err else ""), encoding="utf-8")
        done[row["id"]] = {
            "id": row["id"], "group": row["group"], "capability": row["capability"],
            "turns": nturns, "replies_sent": sent, "seconds": round(time.time() - t0),
            "input_tokens": t_in, "cached_tokens": t_c, "output_tokens": t_out,
            "cost_usd": round(usd, 4), "answer_file": md.name, "error": err,
            "pass": "", "notes": "", "pass_if": row["pass_if"]}
        with open(res_path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(done.values())
        print(f"    {t_in} in ({t_c} cached), {t_out} out, ${usd:.3f}; total ${spent:.2f}", flush=True)

    n = len(done)
    if n:
        print(f"\n{n} prompts, ${spent:.2f} in all, ${spent / n:.3f} per prompt. "
              f"Results: {res_path}. Fill in the 'pass' column (1/0) from the .md answers.")


if __name__ == "__main__":
    main()
