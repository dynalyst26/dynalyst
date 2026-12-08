#!/bin/bash
# One-time setup on Linux or macOS (a server or a laptop). Windows: see INSTALL.md, Part C.
# Run from the repository root:   bash setup_env.sh
# (On a remote server, run it inside tmux or screen: PyTorch, JAX and the AUTO-07p build take a while.)
#
# Packages come from conda-forge only, so it works with Miniforge, Miniconda or Anaconda and never
# meets Anaconda's terms-of-service prompt or a blocked repo.anaconda.com. gfortran (for AUTO-07p):
# on Linux the system's if there is one, else conda-forge's inside the environment; on macOS
# Homebrew's gfortran 16. The compiler that builds AUTO is the one that later compiles every model.
#
#   ENV_NAME=myenv bash setup_env.sh          another environment name
#   USE_SYSTEM_GFORTRAN=1 bash setup_env.sh   use the gfortran already on PATH instead
#   JAX_GPU=1 bash setup_env.sh               the CUDA build of JAX (NVIDIA GPU)
set -e

ENV_NAME="${ENV_NAME:-dynalyst}"
PY_VERSION="3.11"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if ! command -v conda >/dev/null 2>&1; then
  echo "ERROR: conda not found. Install Miniforge first (INSTALL.md, step 2), open a new terminal"
  echo "and run this script again."
  exit 1
fi
source "$(conda info --base)/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
  echo "ERROR: a conda environment called '${ENV_NAME}' already exists (an earlier run?)."
  echo "Remove it and run this script again:"
  echo "    conda deactivate; conda env remove -n ${ENV_NAME} -y; bash setup_env.sh"
  echo "or keep it and use another name:   ENV_NAME=${ENV_NAME}2 bash setup_env.sh"
  exit 1
fi

# AUTO-07p and jaxkineticmodel are shipped as zip files in vendor/
for z in auto-07p jaxkineticmodel; do
  [ -d vendor/$z ] || { command -v unzip >/dev/null && unzip -q vendor/$z.zip -d vendor || python3 -m zipfile -e vendor/$z.zip vendor; }
done

echo "== Checking GPU =="
if nvidia-smi >/dev/null 2>&1; then
  nvidia-smi
  GPU_AVAILABLE=1
else
  echo "No usable NVIDIA GPU from this shell: continuing on CPU (everything works, the knowledge-base"
  echo "index just builds more slowly)."
  GPU_AVAILABLE=0
fi

echo "== Creating conda env: ${ENV_NAME} (Python ${PY_VERSION}, conda-forge) =="
conda create -y -n "${ENV_NAME}" --override-channels -c conda-forge python="${PY_VERSION}"
conda activate "${ENV_NAME}"

echo "== Installing gfortran (builds AUTO-07p and compiles every model it runs) =="
if [ "${USE_SYSTEM_GFORTRAN:-0}" = "1" ]; then
  command -v gfortran >/dev/null || { echo "ERROR: USE_SYSTEM_GFORTRAN=1 but no gfortran on PATH"; exit 1; }
  echo "Using $(command -v gfortran): $(gfortran --version | head -1)"
elif [ "$(uname)" = "Darwin" ]; then
  # macOS: gfortran must match Apple's command-line tools. conda-forge's gfortran (15.x) failed
  # to build AUTO-07p on a current Mac; Homebrew's gcc (gfortran 16) works, so it is used here
  # and recorded as FC for this environment (the build and the notebooks then use the same one).
  if command -v brew >/dev/null 2>&1; then
    brew list gcc >/dev/null 2>&1 || brew install gcc
    FC_PATH="$(brew --prefix)/bin/gfortran"
    [ -x "$FC_PATH" ] || FC_PATH="$(ls "$(brew --prefix)"/bin/gfortran-[0-9]* 2>/dev/null | sort -V | tail -1)"
    conda env config vars set FC="$FC_PATH" >/dev/null
    export FC="$FC_PATH"
    export PATH="$(dirname "$FC_PATH"):$PATH"
  else
    echo "WARNING: Homebrew not found. Installing conda-forge's gfortran instead; if the AUTO-07p"
    echo "build fails, install Homebrew (https://brew.sh), run 'brew install gcc', remove this"
    echo "environment and run setup_env.sh again (INSTALL.md, macOS notes)."
    conda install -y --override-channels -c conda-forge gfortran
  fi
elif command -v gfortran >/dev/null 2>&1; then
  # Linux with a system gfortran (apt/dnf): keep it, as earlier installs did
  echo "Using the system gfortran: $(command -v gfortran) -- $(gfortran --version | head -1)"
else
  # Linux without gfortran (no sudo needed): conda-forge's, inside this environment
  conda install -y --override-channels -c conda-forge gfortran
fi
conda deactivate; conda activate "${ENV_NAME}"     # runs the compiler's activation scripts
FC_NOW="${FC:-gfortran}"
echo "gfortran: $(command -v "$FC_NOW") -- $("$FC_NOW" --version | head -1)"

echo "== Installing PyTorch (used only by the knowledge-base models) =="
# transformers needs torch >= 2.6; the PyPI wheels include CUDA on Linux
pip install "torch>=2.6"

echo "== Installing JAX (jaxkineticmodel pins jax 0.4.35) =="
if [ "${JAX_GPU:-0}" -eq 1 ] && [ "$GPU_AVAILABLE" -eq 1 ]; then
  pip install "jax[cuda12]==0.4.35"
else
  pip install "jax==0.4.35"
  # jax 0.4.35 crashes at import when an nvidia/cuda_nvcc folder without the package is left
  # in the environment; with CUDA_ROOT set it skips that lookup
  conda env config vars set CUDA_ROOT="$CONDA_PREFIX" >/dev/null
  export CUDA_ROOT="$CONDA_PREFIX"
fi

echo "== Installing jaxkineticmodel from vendor/jaxkineticmodel =="
pip install -e vendor/jaxkineticmodel

echo "== Installing the agents, knowledge-base and analysis packages =="
pip install -r requirements.txt

echo "== Installing crnt4sbml (reaction network theory) =="
# --no-deps on purpose: its 2019 pins (numpy 1.16, sympy 1.4, ...) cannot be installed on
# Python 3.11; it runs on current versions. pip then warns about those pins: harmless.
pip install --no-deps "crnt4sbml==0.0.15"

echo "== Installing Dynalyst with the notebook interface and the other model connectors =="
pip install -e ".[notebook,providers]"

echo "== Building AUTO-07p from vendor/auto-07p =="
python scripts/build_auto.py

echo "== Sanity checks =="
python -c "import jax; print('JAX devices:', jax.devices())"
python -c "import torch; print('Torch', torch.__version__, '| CUDA available:', torch.cuda.is_available())"
python -c "from jaxkineticmodel.load_sbml.sbml_model import SBMLModel; print('jaxkineticmodel import OK')"
python -c "from dynalyst.auto_env import ensure_auto_env; ensure_auto_env(); import auto; print('AUTO-07p Python interface OK')"
python -c "import dynalyst.agents.unified_agent; print('agents import OK')"
python -c "import chromadb, sentence_transformers; print('knowledge base (chromadb) import OK')" \
  || echo "WARNING: the knowledge base needs chromadb: pip install -e \".[rag]\""

echo ""
echo "== Setup complete =="
echo "Every new terminal:   conda activate ${ENV_NAME}"
echo "Check AUTO-07p:       python scripts/build_auto.py --check     (folds at -0.3849 and 0.3849)"
echo "Run the tests:        python -m pytest -q -m \"not auto\""
echo "Start the notebooks:  jupyter lab        (on a server: jupyter lab --no-browser --port 9123)"
echo "Next steps (tests, knowledge-base index, API key, notebooks): INSTALL.md, \"After installing\"."
