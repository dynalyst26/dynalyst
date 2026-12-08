# Installing Dynalyst

This guide takes a computer from nothing to running the paper's prompts. Copy **one command at a time** into a
terminal and press Enter. After each step, check that you see what the step says you should see. If you don't,
go to [If something goes wrong](#if-something-goes-wrong) before you go on.

A first install takes 20–40 minutes, mostly downloads and the AUTO-07p build.

## Pick your system

| Your system | conda | Fortran compiler (builds AUTO-07p) | Terminal to use | Go to |
|---|---|---|---|---|
| **Linux**: any distribution, laptop or server, with or without `sudo` | Miniforge | the system's gfortran if there is one, otherwise conda-forge's, installed for you by `setup_env.sh` | Terminal | [Linux](#linux) |
| **macOS**: Apple silicon (M1–M4) or Intel | Miniforge | **gfortran 16** from Homebrew (`brew install gcc`) | Terminal | [macOS](#macos) |
| **Windows 10 or 11** | Miniforge | gfortran from WinLibs (`winget`) | **Miniforge Prompt** | [Windows](#windows) |

After your system's part, every system continues with [After installing](#after-installing-every-system).

**Use Miniforge for conda, not Miniconda or Anaconda.** Miniforge is the free, community version of conda. It
takes packages only from conda-forge, so you never meet Anaconda's terms-of-service prompt
(`CondaToSNonInteractiveError`). It also avoids the "authentication" and `HTTP 403` errors that institutes see when
their network blocks Anaconda's own servers. If you already have Miniconda or Anaconda, you can keep it:
`setup_env.sh` uses conda-forge only. But for the other conda commands in this guide, first run the three lines in
[Already have Miniconda or Anaconda?](#already-have-miniconda-or-anaconda).

Dynalyst itself always runs in its own environment with **Python 3.11**. The Python version of Miniforge's base
environment does not matter.

**What else you need:**

- internet, for the install and for prompts that use BioModels, PubMed or OmniPath;
- about 8 GB of free disk space;
- an API key for a language model. The paper's runs used **Nemotron 3.5 Super** through NVIDIA's API, which has a
  free key:
  1. Sign in at <https://build.nvidia.com>.
  2. Open any model page and choose *Get API Key*.

  The key starts with `nvapi-`. Keep it private: never paste it into a notebook cell that you save or share, or
  into a file that you commit.

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## Linux

Works the same on Ubuntu, Debian, Mint, Red Hat (RHEL), Rocky, AlmaLinux, CentOS and Fedora. You do not need
`sudo`.

**1. On a remote server, open a `tmux` session first,** so that a dropped connection does not stop the install
(skip this on your own laptop):

```bash
tmux new -s dyn
```

If the connection drops, log in again and run `tmux attach -t dyn`.

**2. Install Miniforge.** Check first:

```bash
conda --version
```

- **It prints a version** (from Miniforge, Miniconda or Anaconda): skip to step 3. With Miniconda or Anaconda,
  first run the three lines in [Already have Miniconda or Anaconda?](#already-have-miniconda-or-anaconda).
- **`command not found`:** install Miniforge into your home folder, one line at a time:

```bash
cd ~
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash Miniforge3-$(uname)-$(uname -m).sh -b -p $HOME/miniforge3
$HOME/miniforge3/bin/conda init bash
source ~/.bashrc
conda --version
```

The last line must print a version. (No `curl`? Use `wget` and the same address in quotes instead of `curl -L -O`.)

**3. git and unzip.** Check first:

```bash
git --version
unzip -v | head -1
```

If either is missing, install both. This works without `sudo`:

```bash
conda install -y --override-channels -c conda-forge git unzip
```

**4. Get the code:**

```bash
cd ~
git clone https://github.com/dynalyst26/dynalyst.git
cd dynalyst
```

**5. Build the Dynalyst environment** (15–30 minutes):

```bash
bash setup_env.sh
```

This one script:
- creates the conda environment `dynalyst` (Python 3.11, from conda-forge);
- uses the system's gfortran if there is one, otherwise installs gfortran into the environment (no `sudo` needed);
- installs PyTorch, JAX 0.4.35, jaxkineticmodel, the other packages and Dynalyst itself, with the notebook
  interface;
- builds AUTO-07p and runs a few import checks.

**What you should see at the end:** `AUTO-07p Python interface OK`, `agents import OK` and `== Setup complete ==`.

pip prints lines like "crnt4sbml 0.0.15 requires numpy==1.16.4 … which is incompatible" along the way. They are
harmless: ignore them.

If the script stops because the environment `dynalyst` already exists (from an earlier attempt), see
[Starting again from scratch](#starting-again-from-scratch).

**6. Activate the environment** (do this in every new terminal):

```bash
conda activate dynalyst
```

Go to [After installing](#after-installing-every-system).

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## macOS

**Why the Mac needs gfortran 16.** AUTO-07p is compiled with gfortran, and on a Mac gfortran has to match Apple's
command-line tools. On a current Mac, conda-forge's gfortran (version 15) failed to build AUTO-07p. Homebrew's
gfortran 16 builds it. `setup_env.sh` therefore uses Homebrew's gfortran on a Mac, so install Homebrew and `gcc`
first (steps 2–3).

**1. Apple's command-line tools.** Check first:

```bash
xcode-select -p
```

If it prints an error, install them and finish the window that opens before you go on:

```bash
xcode-select --install
```

If they are installed but old (the Mac was updated since), update them under
*System Settings › General › Software Update*.

**2. Homebrew.** Check first:

```bash
brew --version
```

If it says `command not found`, install Homebrew. It asks for your Mac password:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

On Apple silicon, the installer then prints two `echo … eval …` lines under "Next steps". Run them, or run these
two lines, which do the same:

```bash
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

**3. gfortran 16** (Homebrew's `gcc` includes it):

```bash
brew install gcc
gfortran --version | head -1
```

The last line must say **16** or newer (for example `GNU Fortran (Homebrew GCC 16.2.0) 16.2.0`).

**4. Miniforge.** Check first:

```bash
conda --version
```

If it prints a version, skip to step 5. With Miniconda or Anaconda, first run the three lines in
[Already have Miniconda or Anaconda?](#already-have-miniconda-or-anaconda). If it says `command not found`,
install Miniforge. The command picks the Apple-silicon or Intel version by itself:

```bash
cd ~
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash Miniforge3-$(uname)-$(uname -m).sh -b -p $HOME/miniforge3
$HOME/miniforge3/bin/conda init zsh
```

Then **close Terminal and open a new one**, and check:

```bash
conda --version
```

**5. Get the code and build the environment** (15–30 minutes):

```bash
cd ~
git clone https://github.com/dynalyst26/dynalyst.git
cd dynalyst
bash setup_env.sh
```

On a Mac, the script finds Homebrew's gfortran and records it in the environment, so the AUTO-07p build and the
notebooks always use the same compiler.

**What you should see:**
- `Building AUTO-07p for darwin-arm64-gfortran16` (`darwin-x86_64-…` on Intel);
- at the end, `AUTO-07p Python interface OK` and `== Setup complete ==`.

**6. Activate the environment** (do this in every new Terminal):

```bash
conda activate dynalyst
```

Go to [After installing](#after-installing-every-system).

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## Windows

Windows runs Dynalyst natively. (If you already use WSL with Ubuntu, you can follow [Linux](#linux) inside WSL
instead.) Steps 1–3 run in **PowerShell**; everything after them runs in **Miniforge Prompt**.

**1. git** (in PowerShell). Check first:

```powershell
git --version
```

If it is not recognized:

```powershell
winget install -e --id Git.Git
```

**2. Miniforge** (in PowerShell). If **Miniforge Prompt** is not in the Start menu:

```powershell
winget install -e --id CondaForge.Miniforge3
```

(Or download `Miniforge3-Windows-x86_64.exe` from <https://github.com/conda-forge/miniforge/releases/latest> and
run it with the default options.)

**3. gfortran** (in PowerShell):

```powershell
winget install -e --id BrechtSanders.WinLibs.POSIX.UCRT
```

Then **close PowerShell**. A newly installed program is found only in a newly opened window.

**4. Open Miniforge Prompt** from the Start menu and check that conda and gfortran are found:

```bat
conda --version
gfortran --version
```

Both must print a version. If `gfortran` is not recognized, sign out of Windows and back in, then open Miniforge
Prompt again.

**5. Get the code** (in Miniforge Prompt):

```bat
cd %USERPROFILE%
git clone https://github.com/dynalyst26/dynalyst.git
cd dynalyst
```

**6. Create the environment:**

```bat
conda create -y -n dynalyst --override-channels -c conda-forge python=3.11
conda activate dynalyst
conda env config vars set CUDA_ROOT=%CONDA_PREFIX%
conda deactivate
conda activate dynalyst
```

**7. Install the packages,** one line at a time. These are the same steps `setup_env.sh` runs on Linux and macOS:

```bat
python -m zipfile -e vendor\jaxkineticmodel.zip vendor
pip install "torch>=2.6"
pip install "jax==0.4.35"
pip install -e vendor\jaxkineticmodel
pip install -r requirements.txt
pip install --no-deps "crnt4sbml==0.0.15"
pip install -e ".[notebook,providers]"
```

Ignore the "crnt4sbml 0.0.15 requires …" lines pip prints.

**8. Build AUTO-07p:**

```bat
python scripts\build_auto.py
```

**What you should see:** `Building AUTO-07p for win32-amd64-gfortran…`, then
`Check passed: AUTO found the two folds`.

In every new Miniforge Prompt, start with `cd %USERPROFILE%\dynalyst` and `conda activate dynalyst`. On Windows,
type `\` instead of `/` in the paths below.

Go to [After installing](#after-installing-every-system).

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## After installing (every system)

All commands run in the `dynalyst` folder, with the environment active (`conda activate dynalyst`).

**1. Check AUTO-07p:**

```bash
python scripts/build_auto.py --check
```

**You should see:** `Check passed: AUTO found the two folds (LP [-0.3849, 0.3849], expected -/+0.3849)`.

**2. Run the tests.** This needs no API key and takes about 5 minutes:

```bash
python -m pytest -q -m "not auto"
```

**You should see:** a last line with only "passed" (and "skipped"), and no "failed".

**3. Build the knowledge-base index** (recommended; 10–30 minutes). It lets the agent search the jaxkineticmodel
code, its documentation and the saved model descriptions. Every tool works without it:

```bash
python -m dynalyst.rag.build_index --chunks data/chunks_code.jsonl data/chunks_docs.jsonl data/chunks_models.jsonl --device cpu
```

With an NVIDIA GPU, use `--device cuda`; it's faster.

**4. Start JupyterLab.**

**On your own computer** (laptop or desktop):

```bash
jupyter lab
```

Your web browser **opens JupyterLab by itself** after a few seconds. If no browser window opens, copy the
`http://localhost:8888/lab?token=…` link from the terminal into your browser. Keep the terminal open while you
work, because closing it stops JupyterLab.

**On a remote server** (no browser there), start it on a fixed port:

```bash
jupyter lab --no-browser --port 9123
```

Then, **on your laptop**, open a new terminal (PowerShell on Windows) and connect to it:

```bash
ssh -L 9123:localhost:9123 your_username@your_server
```

Then open the `http://localhost:9123/lab?token=…` link that the server printed in your laptop's browser.

If the server says "The port 9123 is already in use, trying another port", it moves to the next free number. Use
that number in the `ssh` line and in the link.

**5. Run the paper's prompts.** In JupyterLab open `notebooks/benchmarks/`. `README.md` there lists which prompts
each notebook holds and where each result is in the paper. In each notebook:

1. Run the **key cell** (the first code cell) and paste your `nvapi-…` key. It is kept only in this session and
   never saved in the notebook.
2. Run the **setup cell**. Choose **Nemotron 3.5 Super VL 120B - NVIDIA API (free)** and leave its key box empty.
3. Run the **files cell**. It copies the extra model files into `data/`.
4. Run the prompt cells one by one, from the top.
   - A cell with `new_chat()` starts a fresh conversation.
   - If Dynalyst stops to ask something (for example which parameter to continue), the `reply("yes")` cell under
     the prompt answers it. It does nothing if no question was asked, so you can run every cell in order.

Under each prompt you see the prompt, then the answer, then its figures and tables. Only `01_markevich_run.ipynb`
also shows every agent step and tool call, to show how Dynalyst works. In any other notebook, run `show_steps()` in
a cell to see them too (`show_steps(False)` hides them again). The full record of every run, with every tool call,
is saved in `outputs/runs/`.

After installing new code (`git pull`), use *Kernel › Restart* in each open notebook before running it again.

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## Every later session

```bash
cd ~/dynalyst                # Windows (Miniforge Prompt): cd %USERPROFILE%\dynalyst
conda activate dynalyst
jupyter lab                  # on a server: jupyter lab --no-browser --port 9123, then the ssh tunnel
```

## Getting the latest version

```bash
cd ~/dynalyst
git pull
conda activate dynalyst
pip install -e ".[notebook,providers]"
python scripts/build_auto.py --check
```

If `git pull` refuses because of local changes, run `git stash` first, then `git pull` again.

## Starting again from scratch

When an earlier attempt failed halfway, remove what it left and start the install again from "Get the code":

```bash
conda deactivate
conda env remove -n dynalyst -y
cd ~
rm -rf ~/dynalyst
```

On Windows (Miniforge Prompt): `conda deactivate`, `conda env remove -n dynalyst -y`, `cd %USERPROFILE%`,
`rmdir /s /q dynalyst`.

## Already have Miniconda or Anaconda?

Point conda at conda-forge only. This stops the terms-of-service and authentication errors. Run these once; the
first line may say `defaults` is not in the list, which is fine:

```bash
conda config --remove channels defaults
conda config --add channels conda-forge
conda config --set channel_priority strict
```

If conda still asks you to accept terms of service, install Miniforge instead (your system's part above) and use
it for Dynalyst.

<p align="center"><img src="docs/divider.png" alt="" width="100%" height="6"></p>

## If something goes wrong

| What you see | What to do |
|---|---|
| `conda: command not found` right after installing Miniforge | Open a new terminal, or run `source ~/.bashrc` (macOS: `source ~/.zshrc`). |
| `CondaToSNonInteractiveError: Terms of Service have not been accepted` | You are using Miniconda or Anaconda. Run the three lines in [Already have Miniconda or Anaconda?](#already-have-miniconda-or-anaconda), or install Miniforge. |
| `HTTP 401`, `HTTP 403`, "unauthorized" or "authentication" from conda | Your network blocks Anaconda's servers. Same fix: conda-forge only, or Miniforge. |
| `setup_env.sh` says the environment `dynalyst` already exists | An earlier attempt left it. See [Starting again from scratch](#starting-again-from-scratch), or use another name: `ENV_NAME=dynalyst2 bash setup_env.sh`. |
| `destination path 'dynalyst' already exists` from `git clone` | The folder is there from an earlier attempt: [Starting again from scratch](#starting-again-from-scratch). |
| **macOS:** the AUTO-07p build fails (`FAILED: gfortran …`, linker or `ld:` errors) | gfortran is too old for this macOS. Install gfortran 16: `brew install gcc`. Check that `gfortran --version` says 16, then start again from scratch, so `setup_env.sh` picks it up. Also update Apple's command-line tools (macOS step 1). |
| AUTO-07p "was built for this platform with another compiler" | The compiler changed since AUTO-07p was built. In the activated environment: `python scripts/build_auto.py --force`, then *Kernel › Restart* in the notebook. |
| `gfortran` not found, or `FAILED` while building AUTO-07p (Linux) | `conda activate dynalyst`, then `conda install -y --override-channels -c conda-forge gfortran`, then `python scripts/build_auto.py --force`. |
| `gfortran` not recognized (Windows) | Run `winget install -e --id BrechtSanders.WinLibs.POSIX.UCRT` in PowerShell, sign out and back in, open a new Miniforge Prompt, then `conda activate dynalyst` and `python scripts\build_auto.py`. |
| `import jax` fails with `TypeError: expected str, bytes or os.PathLike object, not NoneType` | Linux and macOS: `conda env config vars set CUDA_ROOT="$CONDA_PREFIX"`. Windows: `conda env config vars set CUDA_ROOT=%CONDA_PREFIX%`. Then `conda deactivate` and `conda activate dynalyst`. |
| `NameError: name 'nn' is not defined`, or "Disabling PyTorch because PyTorch >= 2.6 is required" | PyTorch is too old: `pip install "torch>=2.6"`. |
| pip prints "crnt4sbml 0.0.15 requires numpy==1.16.4 … which is incompatible" | Harmless; ignore it. crnt4sbml is installed with `--no-deps` on purpose, and it works with the newer packages. |
| The browser does not open after `jupyter lab` | Copy the `http://localhost:8888/lab?token=…` link from the terminal into your browser. |
| "This site can't be reached" / "localhost refused to connect" (server) | The tunnel is missing or uses another port. Use the port number in the server's "is running at" line in both the `ssh -L` command and the link. |
| The notebook cannot import `dynalyst` | Start `jupyter lab` from the activated `dynalyst` environment, inside the `dynalyst` folder. |
| `No module named 'ipywidgets'` or `'langchain_google_genai'` | `pip install -e ".[notebook,providers]"`, then *Kernel › Restart*. |
| `404 Not Found` from the language model | Your key cannot use that model. Check the key at build.nvidia.com, or choose another model in the setup cell. |
| A prompt that uses BioModels, PubMed or OmniPath fails | Check the internet connection; these tools fetch data online. |
| A cell runs for a very long time | *Kernel › Interrupt*. After a restart, run the key, setup and files cells again. |
| `Cannot open file …/vendor/auto-07p/src/auto_constants.f90` while building | `vendor/auto-07p` holds only old build output. `rm -rf vendor/auto-07p`, then `python scripts/build_auto.py` (it unpacks the source again). |
| "AUTO-07p … has not been built for linux-x86_64" in a notebook | AUTO-07p is built per copy of the repository, inside its own `vendor/` folder. Build it in the folder Jupyter runs from: `python scripts/build_auto.py`, then *Kernel › Restart*. |
| "the model service is rate-limiting this key" | The free NVIDIA key is shared; Dynalyst waits and retries by itself (60–240 s). Run one notebook at a time. |
| An answer stops at "reached its limit of … analyses" | Nothing is lost: run `reply("yes")` (or the `reply(limit="yes")` cell after the prompt) to let it go on to the answer. |

If your problem is not here, open an issue on GitHub with the last 20–30 lines of the terminal output and the
step where it happened.

## What to expect when you rerun the prompts

Language models do not give the same text twice, even with the same settings, so a rerun gives the same
analyses and numbers in different words. The numbers computed by the tools (fold and Hopf points, steady states,
periods) agree with the paper's to the precision it reports. Choices the language model makes can differ between
runs, as the paper reports for its repeated runs (for example the continuation range of an open question).

The exact package versions of the paper's Linux runs are in `env/requirements-lock.txt`. If a newer release of a
package breaks something, install those versions in the `dynalyst` environment:

```bash
pip install -r env/requirements-lock.txt
```
