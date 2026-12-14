# Early Returns

The project was formerly `polling2026` and was renamed on November 23, 2026 (SI-9).

This repository contains a forecast of the 2026 midterm Senate and House races, along with a scorecard that evaluates
the forecast against the results after the election, both of which are live at https://earlyreturns.vikramrai.com.
The final forecast was frozen on November 3, 2026, under the tag `final-forecast-2026`; its outputs in `data/final/`
are never rewritten. The method is described in `FORECAST.md`, the plan and its history are in `PLAN.md`, and
`DATA.md` catalogues the data sources and the datasets derived from them.

## Environment

The project runs on Python 3.14.3, managed by uv, with the exact package versions pinned in `uv.lock`. The virtual
environment is kept outside OneDrive, at `$HOME\.venvs\polling2026` (for example, `C:\Users\<you>\.venvs\polling2026`),
because OneDrive would otherwise try to sync its thousands of files. As a result, the environment is specific to each
device: a fresh clone, or this folder synced to a new machine, will not have one until it is created.

### First-time setup on a new device

In PowerShell:

1. Install uv (once per machine), then open a new terminal so it is on `PATH`, and check it:

   ```powershell
   winget install --id=astral-sh.uv -e
   # or: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   uv --version
   ```

   No system Python is needed: uv downloads and manages CPython 3.14.3 itself.

2. From the repo root, point uv at the out-of-OneDrive location and create the environment. uv creates the folder,
   downloads Python 3.14.3 if this machine does not have it, and installs exactly what `uv.lock` lists:

   ```powershell
   $env:UV_PROJECT_ENVIRONMENT = "$HOME\.venvs\polling2026"   # this session only
   uv sync --locked --managed-python --python 3.14.3
   ```

3. Check it:

   ```powershell
   & "$HOME\.venvs\polling2026\Scripts\python.exe" --version   # Python 3.14.3
   & "$HOME\.venvs\polling2026\Scripts\python.exe" -c "import numpy, pandas, scipy, statsmodels, lxml, PIL; print('ok')"
   ```

   JAX, NumPyro and ArviZ, which EC-10's joint Bayesian model uses, run on the CPU, so no CUDA is needed. To check
   them:

   ```powershell
   & "$HOME\.venvs\polling2026\Scripts\python.exe" src/model/ec10_smoke.py   # 9 of 9 checks pass
   ```

   `run_scorecard.py --parse` re-parses saved snapshots, some of which are gitignored (see `.gitignore`). On a bare
   `git clone`, run `python src/run_scorecard.py`, which fetches, before `--parse`.

4. **Optional:** An FEC API key can go in `.env` at the repo root, as `fec_api_key=...`; the file is gitignored.
   Without a key, the FEC collectors use `DEMO_KEY`, which is rate-limited. If the folder is synced by OneDrive,
   `.env` comes with it.

If PowerShell refuses `Activate.ps1` below because scripts are disabled, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or call `python.exe` by its full path instead.

### Updating the environment

The same command updates the environment after `uv.lock` changes, for example after pulling an upgrade. In each new
PowerShell session, run:

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$HOME\.venvs\polling2026"   # this session only
uv sync --locked --managed-python --python 3.14.3
```

Set `UV_PROJECT_ENVIRONMENT` per session, not as a permanent user variable, because a permanent variable would apply
to every uv project on the machine. Without it, `uv sync` and `uv run` create `.venv/` inside this folder, in
OneDrive, where it is gitignored but slow.

Run scripts with the environment's interpreter, directly or after activating it:

```powershell
& "$HOME\.venvs\polling2026\Scripts\python.exe" src/run_scorecard.py --build
# or, once per session:
& "$HOME\.venvs\polling2026\Scripts\Activate.ps1"
python src/run_scorecard.py --build
```

Python is pinned by the environment, not by a `.python-version` file, because Cloudflare's build image reads that
file when it deploys `site/`. `pyproject.toml` only requires 3.14.3 or later within 3.14.

The environment that matches the frozen forecast is tagged `env-2026`. To rebuild it exactly, run
`git checkout env-2026 -- pyproject.toml uv.lock` and then the `uv sync` command above.

## Commands

| Command | What it does |
|---|---|
| `python src/run_scorecard.py` | Daily during counting: fetch results, then score. `--build` previews the site locally. |
| `python src/run_scorecard.py --manual` | Also read official results downloaded by hand into `data/raw/official_manual/<ST>/<date>/`. |
| `python src/run_scorecard.py --parse` | Re-parse the saved snapshots without fetching. After an upgrade, `git diff data/scorecard` should be empty. |
| `python src/check_scorecard.py` | Check a scorecard refresh against the last commit before publishing: HOLD, REVIEW or CLEAN. |
| `python src/model/single_race.py house --state TN --district 7 --date 2025-12-02` | Forecast one House special (or `senate --state GA --date 2021-01-05 --inc -1`, or `governor --state VA --date 2025-11-04 --votehub ...`) from data before its date; `--poll D,R` adds polls. `backtest` scores every House special since 2008. |
| `python src/site/history.py` | Rebuild the Election data pages (`site/history/`, linked from the header on every page) and their CSV downloads from the committed data. `python src/collect/generic_ballot.py` rebuilds the daily generic-ballot series they use. |
| `python src/site/build.py` | Rebuild the site outside the Election data pages: the 2026 forecast page (`site/2026/forecast/`), its downloads (`site/2026/data/`), the landing page, `404.html` and `_redirects`. The header, the footer and the landing page come from `src/site/site.json`; after changing it, run `python src/site/build.py --all`, which rebuilds the Election data pages as well (the daily scorecard job runs it without `--all`, because those pages carry a build date). |
| `python src/postmortem/<script>.py` | Post-mortem and historical analyses (what-if environment, where the House missed, history, state-level error). Each writes to `data/postmortem/`; see `src/postmortem/README.md`. |
| `python src/check_frozen.py` | Rebuild the model from the frozen inputs and compare every file in `data/final/`. |
| `python src/run_all.py` | The pre-election refresh. It refuses to run after polls closed on Nov 3, 2026. |

## Styles, modes and font

Every page uses one stylesheet, `site/assets/site.css`, which defines each colour once per mode. Light is the
default; dark applies when the reader's device asks for it, or when the reader picks it with the switch in the top
row, and the browser keeps that choice. The comment at the top of the file says what each colour is for. There are
two rules to keep when adding a chart:

- Blue and red are the parties everywhere. Amber never shares a chart with them, because the two are too close for
  colour-blind readers; a trend line or highlight in a party chart is grey or ink.
- Charts without parties use the series colours in order (`tint`, `ochre`, `teal`, then `plum`). In dark mode the
  first is a pale grey, because a navy on a dark card cannot be told from Democratic blue.

The page scripts read colours from the stylesheet when they draw, and redraw when the mode changes.

The font is IBM Plex Sans, in IBM's unmodified files under the SIL Open Font License 1.1. The files are in
`site/assets/fonts/` for the pages and in `src/site/fonts/` for the link-preview image (`site/og.png`), each with its
`LICENSE.txt`.

## Upgrading packages or Python

Upgrades are deliberate. `uv sync` never moves a version; only `uv lock --upgrade` does.

1. Work on a branch: `git switch -c upgrade-YYYY-MM-DD`.
2. Update the lock: `uv lock --upgrade` for everything, or `uv lock --upgrade-package pandas` for one package. The
   ranges in `pyproject.toml` stop at the next major version; raising a ceiling is its own decision. For a new
   Python, change `requires-python` and the `--python` version.
3. Update the environment with the `uv sync` command above, then commit any code changes on the branch. The check
   rebuilds committed code and refuses to run while model code or inputs have uncommitted changes.
4. Run `python src/check_frozen.py`. It takes a few minutes and works in a temporary git worktree, so the working
   copy is never touched. There are three possible results:
   - **FAIL:** A deterministic output changed (poll averages, pollster effects, `mu`, `sd` or regressions, that is,
     the model itself), a headline number such as a control probability or seat mean moved beyond its simulation
     noise, or a file was not rebuilt. Find the cause before merging.
   - **PASS WITH WARNINGS:** Everything above held, but a few simulation outputs landed outside their usual noise.
     A near-50/50 race changing favourite reshuffles the most likely maps and flip lists, so an occasional warning
     is expected after a numpy upgrade. Many warnings, or large multiples, deserve a look.
   - **PASS:** Simulation outputs are within noise, that is, within 5x their seed-to-seed movement across 20 seed
     shifts (in `data/checks/sim_noise.json`), and everything else is identical or equal to rounding.

   A numpy upgrade can change the random draws, which shows up as "sim noise". The deprecation warnings it lists
   are the to-do list for the next major version.
   `--ref final-forecast-2026` runs the frozen code itself, to separate package effects from code changes.
   `--seed-shift 9` is a self-test of the tolerances. It changes the random draws as a numpy upgrade would and
   should come out as "sim noise". Recalibrate with `--calibrate-noise` (five rebuilds in parallel) only if the
   simulation design changes.
5. Run `python src/run_scorecard.py --parse --build` and check that `git diff data/scorecard site` is empty. An empty
   diff means the scorecard re-parses the same snapshots to the same numbers and the page, with the frozen forecast
   and the scorecard, is rebuilt byte for byte.
6. Merge.

## Deploying

Cloudflare redeploys `site/` on every push to `main`; no Python runs at deploy time. In the Worker's build settings,
set `SKIP_DEPENDENCY_INSTALL=1` so the build image does not try to install the Python packages from `uv.lock`. After
any push, check that the live page has updated.
