"""Run levels of notebooks/benchmarks/17_biological_ladder.ipynb without a browser, and write each answer
(plots embedded) into notebooks/benchmarks/<label>/17_biological_ladder.ipynb as soon as it is done.

    python -u scripts/run_ladder.py --label nemotron_ladder --model openai:nvidia/nemotron-3.5-super-vl-120b-a12b \
        --questions B1 --repeats 3

The prompts are read from the notebook itself, so the run sends exactly what the notebook holds. Each run is a
fresh session with approval "auto" (as ask_auto) in its own process, after the notebook's clean-slate reset
(fresh_disk). Answers go to outputs/compare/<label>/ (results.csv and <id>.md); a rerun skips ids already done,
so a stopped run is continued with the same command. --levels iso (default) runs the isolated L3b only;
--levels all also runs the cumulative ladder L0-L6.
"""
import argparse
import ast
import base64
import csv
import os
import re
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BENCH = ROOT / "notebooks" / "benchmarks"
NB = BENCH / "17_biological_ladder.ipynb"
RUNNER = ROOT / "scripts" / "run_capability_compare.py"
IMG = re.compile(r"!\[([^\]]*)\]\(([^)]+\.png)\)")
LINK = re.compile(r"\]\((outputs/[^)]+)\)")


def levels(nb):
    """[(question, level, cell indices, turns)] in notebook order; a level starts at a cell with fresh_disk()."""
    out, head = [], None
    for i, c in enumerate(nb.cells):
        if c.cell_type == "markdown":
            m = re.match(r"###\s+(B\d)\s+(\S+)(?:\s+(isolated))?", c.source)
            head = (m.group(1), m.group(2).rstrip(":") + ("-iso" if m.group(3) else "")) if m else None
            continue
        m = re.search(r"ask_auto\((.+)\)\s*$", c.source, re.S)
        if not (head and m):
            continue
        text = ast.literal_eval(m.group(1))
        if "fresh_disk()" in c.source:
            out.append((head[0], head[1], [i], [text]))
        elif out:
            out[-1][2].append(i)
            out[-1][3].append(text)
    return out


def md_out(nbformat, text, up):
    return nbformat.v4.new_output("display_data", data={"text/markdown": LINK.sub(rf"]({up}\1)", text)})


def outputs_for(nbformat, text, up):
    outs, pos = [], 0
    for m in IMG.finditer(text):
        if text[pos:m.start()].strip():
            outs.append(md_out(nbformat, text[pos:m.start()].strip(), up))
        png = ROOT / m.group(2)
        outs.append(nbformat.v4.new_output("display_data", data={
            "image/png": base64.b64encode(png.read_bytes()).decode(), "text/plain": m.group(1)})
            if png.exists() else md_out(nbformat, f"*(plot not found: {m.group(2)})*", up))
        pos = m.end()
    if text[pos:].strip():
        outs.append(md_out(nbformat, text[pos:].strip(), up))
    return outs


def fill(label, repeats):
    """Paste every saved answer under its prompt cell, one block per repeat (all questions, so runs
    made elsewhere and copied into outputs/compare/<label>/ show up too)."""
    import nbformat
    nb = nbformat.read(NB, as_version=4)
    items = levels(nb)
    src = ROOT / "outputs" / "compare" / label
    up = "../" * len((BENCH / label).relative_to(ROOT).parts)
    for q, lvl, idxs, turns in items:
        for i in idxs:
            nb.cells[i].outputs, nb.cells[i].execution_count = [], None
        # every repeat saved so far, whatever --repeats this run used
        for r in sorted(int(p.stem.rsplit("_r", 1)[1]) for p in src.glob(f"{q}_{lvl}_r*.md")):
            md = src / f"{q}_{lvl}_r{r}.md"
            text = md.read_text(encoding="utf-8")
            parts = re.split(r"^### (.+)\n", text, flags=re.M)      # [preamble, header, body, header, body, ...]
            cell = 0
            for k in range(1, len(parts) - 1, 2):
                if parts[k].strip() in turns:
                    cell = turns.index(parts[k].strip())
                    head = f"---\n**Run {r}**"
                else:                                               # a reply to a question (the analysis limit)
                    head = f"**Reply sent:** {parts[k].strip()}"
                nb.cells[idxs[cell]].outputs += [md_out(nbformat, head, up)] + outputs_for(nbformat, parts[k + 1], up)
            err = re.search(r"\n\nERROR: (.+)", text)
            if err:
                nb.cells[idxs[cell]].outputs.append(md_out(nbformat, f"**Run {r} stopped with an error:** {err.group(1)}", up))
    (BENCH / label).mkdir(exist_ok=True)
    nbformat.write(nb, BENCH / label / NB.name)


def child(argv):
    """One prompt, in its own process, with approval 'auto' (as ask_auto)."""
    if sys.platform == "win32":     # high CPU priority (a child does not inherit it on Windows)
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x80)
    else:
        try:
            os.nice(-5)
        except OSError:             # needs root; run at normal priority otherwise
            pass
    import dynalyst.orchestration.agent as a
    init = a.Agent.__init__

    def auto(self, *args, **kw):
        kw["approval"] = "auto"
        init(self, *args, **kw)
    a.Agent.__init__ = auto
    sys.argv = [str(RUNNER)] + argv
    runpy.run_path(str(RUNNER), run_name="__main__")


def main():
    if sys.argv[1:2] == ["--child"]:
        return child(sys.argv[2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--questions", default="B1,B2,B3")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--levels", choices=["iso", "all"], default="iso")
    ap.add_argument("--price-in", default="0")
    ap.add_argument("--price-out", default="0")
    ap.add_argument("--price-cached", default=None)
    ap.add_argument("--budget", default="1")
    a = ap.parse_args()

    import nbformat
    from dynalyst import config
    # the notebook's files cell: model files from model_files/ into data/ (only those not already there)
    dest = {".xml": config.DATA_DIR / "sbml_models", ".ode": config.DATA_DIR / "sbml_models",
            ".csv": config.DATA_DIR / "timecourses", ".pdf": config.PAPERS_DIR}
    for f in sorted((BENCH / "model_files").iterdir()):
        d = dest.get(f.suffix.lower())
        if d and not (d / f.name).exists():
            d.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, d / f.name)
    nb = nbformat.read(NB, as_version=4)
    reset = {"config": config}
    exec(next(c.source for c in nb.cells if c.cell_type == "code" and "def fresh_disk" in c.source), reset)

    qs = {q.strip() for q in a.questions.split(",")}
    items = [it for it in levels(nb) if it[0] in qs and (a.levels == "all" or it[1].endswith("-iso"))]
    out = ROOT / "outputs" / "compare" / a.label
    out.mkdir(parents=True, exist_ok=True)
    prompts = out / "prompts.csv"
    cols = ["id", "core", "covers", "group", "capability", "prompt", "follow_ups", "replies", "pass_if",
            "paper_nemotron_result", "tools_expected"]
    rows = [{"id": f"{q}_{lvl}_r{r}", "group": "Biological ladder", "capability": f"{q} {lvl}", "prompt": turns[0],
             "follow_ups": " || ".join(turns[1:]), "replies": "", "pass_if": "see the notebook's score sheet"}
            for q, lvl, _, turns in items for r in range(1, a.repeats + 1)]
    if prompts.exists():                       # keep rows written by another run of this label
        old = {r["id"]: r for r in csv.DictReader(open(prompts, encoding="utf-8"))}
        old.update({r["id"]: r for r in rows})
        rows_all = list(old.values())
    else:
        rows_all = rows
    with open(prompts, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(rows_all)

    res = out / "results.csv"
    for row in rows:
        done = {r["id"] for r in csv.DictReader(open(res, encoding="utf-8"))} if res.exists() else set()
        if row["id"] in done:
            continue
        reset["fresh_disk"]()
        print(f"[ladder] {row['id']} starts", flush=True)
        cmd = [sys.executable, "-u", __file__, "--child", "--label", a.label, "--model", a.model,
               "--price-in", a.price_in, "--price-out", a.price_out, "--budget", a.budget,
               "--prompts", str(prompts), "--only", row["id"]]
        if a.price_cached:
            cmd += ["--price-cached", a.price_cached]
        subprocess.run(cmd, cwd=ROOT)
        fill(a.label, a.repeats)
        print(f"[ladder] {row['id']} done; notebook: {BENCH / a.label / NB.name}", flush=True)
    fill(a.label, a.repeats)
    print("[ladder] all done", flush=True)


if __name__ == "__main__":
    main()
