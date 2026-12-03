"""Prepare a copy of Dynalyst for the autonomy test (19_autonomy_autophagy_papers.ipynb).

Moves every autophagy-related model file and paper that ships with Dynalyst into _hidden_for_autonomy/
and removes their entries from the knowledge-base chunk files, so that no local file can hint at an
answer. Nothing is deleted: move the files back from _hidden_for_autonomy/ to undo.

Run it from the root of the COPY (never in the folder you push to git), BEFORE building the index:
    python scripts/hide_autophagy_material.py
"""
import json, re, shutil
from pathlib import Path

ROOT = Path.cwd()
assert (ROOT / "dynalyst" / "__init__.py").exists(), "run this from the Dynalyst folder (the copy)"
assert not (ROOT / ".git").exists(), "this folder is a git clone: run this only in a separate copy (see the notebook)"
HIDE = ROOT / "_hidden_for_autonomy"
PAT = re.compile(r"kapuy|autophag|apoptos|mtor|ampk|ulk1|beclin|PMC4423012|PMC7988068", re.I)

moved = []
for d in [ROOT / "data" / "sbml_models", ROOT / "data" / "papers", ROOT / "data" / "timecourses",
          ROOT / "models", ROOT / "notebooks" / "benchmarks" / "model_files"]:
    if not d.exists():
        continue
    for f in sorted(d.iterdir()):
        if f.is_file() and PAT.search(f.name):
            dest = HIDE / f.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dest)
            moved.append(str(f.relative_to(ROOT)))

dropped = {}
for chunks in sorted((ROOT / "data").glob("chunks_*.jsonl")):
    lines = [l for l in chunks.read_text(encoding="utf-8").splitlines() if l.strip()]
    keep = [l for l in lines if not PAT.search(json.loads(l)["metadata"].get("source_name") or "")]
    if len(keep) < len(lines):
        (HIDE / "data").mkdir(parents=True, exist_ok=True)
        shutil.copy2(chunks, HIDE / "data" / chunks.name)          # backup of the full file
        chunks.write_text("\n".join(keep) + "\n", encoding="utf-8")
        dropped[chunks.name] = len(lines) - len(keep)

idx = ROOT / "data" / "papers" / "index.json"
if idx.exists():
    d = json.loads(idx.read_text(encoding="utf-8"))
    d2 = {k: v for k, v in d.items() if not PAT.search(k)}
    if len(d2) < len(d):
        idx.write_text(json.dumps(d2, indent=2), encoding="utf-8")

print("moved to _hidden_for_autonomy/:", *moved, sep="\n  ")
print("chunks removed:", dropped)
print("Now build the index in this copy (it must not contain the old entries).")
