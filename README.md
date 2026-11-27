# OMNISCIENCE v2 — Ultra Lotto 6/58 Research & Prediction Platform

OMNISCIENCE ingests the **official PCSO Ultra Lotto 6/58 archive**, tests it for any departure
from a fair draw, builds 12 independent predictive models, validates every one of them
walk-forward against the exact combinatorial baseline, combines only what earns its place
into a conservative adaptive ensemble, and publishes ranked numbers and six-number
combinations with honest uncertainty.

> **Scientific stance.** Under a fair draw every one of the C(58,6) = **40,475,358**
> combinations has probability 1/40,475,358 and every number has inclusion probability
> 6/58 ≈ 0.10345. OMNISCIENCE reports a deviation from those values only when it survives
> out-of-sample testing, multiple-testing correction and selection-aware simulation.
> If no signal exists, the system says so.

---

## 1. Installation (any Windows PC)

1. Copy the project folder to the PC (USB, network share, zip — any location works; no paths are hard-coded).
2. Double-click **`Setup OMNISCIENCE.bat`** — or simply double-click **`Start OMNISCIENCE Dashboard.bat`**,
   which runs the setup automatically the first time.

The setup script (`scripts/setup.ps1`, safe to re-run any time):
* finds Python 3.10+ (3.12 recommended); if none is installed it offers to install Python 3.12 with
  `winget` (or tells you where to download it);
* creates `.venv` — or **rebuilds it if it was copied from another PC** (a virtual environment only
  works on the PC that created it, so copying it along is harmless but it will be replaced);
* installs the exact tested package versions from `requirements-lock.txt`, falling back to compatible
  versions from `requirements.txt` if the pinned ones are unavailable for that Python version;
* verifies the installation and tells you whether the local database is empty.

Internet access is needed once for the packages, and whenever results are downloaded from PCSO.
Linux/macOS: `./setup.sh` then `./start_dashboard.sh`.

Manual alternative: `python -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements-lock.txt`,
`.venv\Scripts\python -m pip install --no-deps -e .`

### Moving to a new PC (keeping your data)

| On the old PC | On the new PC |
|---|---|
| Dashboard → Control centre → **Backup & restore → Download backup** (or `omniscience backup`) | Copy the project folder (without data is fine), double-click **Start OMNISCIENCE Dashboard.bat** |
| | On the welcome screen choose **Restore a backup from another PC** and pick the zip |

The backup holds the draw database with verification stamps, audit log and discrepancies, raw PCSO
page snapshots, imports, the model registry, reports, predictions and (optionally) analysis run
states so interrupted runs can be resumed on the new PC. Caches (`checkpoints/`, `logs/`, `.venv`) are
left out and rebuilt automatically. Restoring never deletes anything: files it replaces are kept in
`backups/pre-restore-<time>/`. Configuration is restored only if you tick that option.

Starting fresh instead? The welcome screen's **Download official archive & run first analysis**
fetches the full PCSO archive and produces the first predictions (`omniscience first-run`).

The Windows scheduled task is per-PC: register it again on the new PC with
`scriptsegister_windows_task.ps1` (it uses the folder it is in, wherever that is).

## 2. Quick start

```powershell
# 1. download the full official archive (2016 → today) into the SQLite store
.venv\Scripts\python -m omniscience fetch-pcso

# 2. check data quality
.venv\Scripts\python -m omniscience validate

# 3. run the analysis (quick | standard | deep | extended)
.venv\Scripts\python -m omniscience run --mode standard

# 4. after each draw: fetch new results and re-predict
.venv\Scripts\python -m omniscience sync
.venv\Scripts\python -m omniscience run --mode live
```

Reports land in `reports/<experiment-id>/REPORT_A…E.md`; predictions in `predictions/`.

## 3. Commands

| Command | Purpose |
|---|---|
| `fetch-pcso [--start D] [--end D]` | Download official results (yearly chunks, polite delay, raw pages snapshotted) |
| `sync [--days 14]` | Check for newly published results |
| `monitor [--once]` | Wait for each scheduled draw (Tue/Fri/Sun 21:00 PHT), sync with retries, re-run `live` mode when a new draw appears |
| `import-pcso-html FILE…` | Import PCSO result pages saved from a browser (fallback if automated access is blocked) |
| `ingest [--file F …]` | Import CSV / Excel / JSON / SQLite files (configured in `data.historical_files` or via flags) |
| `reconcile [--apply]` | Re-fetch official records and compare with the store; `--apply` corrects mismatches (audited) |
| `discrepancies [--all]` | List open/resolved discrepancies |
| `correct KEY --numbers … --reason …` | Explicit, audited manual correction |
| `validate` | Data-quality summary (rules, duplicates, schedule gaps, integrity hashes) |
| `status` | Store size, last draw, next scheduled draw, current champion model |
| `run --mode M [--seed S] [--n-jobs J] [--resume ID]` | Full pipeline + Reports A–E |
| `backup [--out F]` / `restore F` | Move data between PCs (also in the dashboard) |
| `first-run` | Empty install: download the archive and run a first analysis |
| `ui [--port P] [--export FILE]` | Results dashboard in the browser, or an offline HTML snapshot |
| `simulate` / `run-synthetic` | Synthetic datasets (fair, biased, carry-over) for testing; never enter the official store |

## 4. Execution modes

| Mode | Models | MC sims | Refit | Robustness | Typical time (1,567 draws) |
|---|---|---|---|---|---|
| `quick` | 6 | 99 | every 25 | — | seconds |
| `standard` | 10 | 499 | every 10 | power analysis | ~1 min |
| `deep` | 12 (incl. GBM, MLP) | 1,999 | every 5 | permutation, fair-lottery simulation, seed stability | tens of minutes – hours |
| `extended` | 12 | 9,999 | every draw | 200 permutations, 200 simulations, 200 tuning trials/model | many hours (checkpointed) |
| `live` | 8 | 199 | every 10 | — | ~1 min, reuses cache |

Refit cadence is the more frequent of the mode value and a model's own `refit_every` in `model_config.yaml`.
Long runs are checkpointed per stage: if interrupted, rerun with `--resume <experiment-id>`.
Identical backtests (same data, model, parameters, code) are cached in `checkpoints/backtest_cache`.
Adaptive stopping ends hyperparameter searches after `patience` trials without improvement.

## 5. Data

### Official source
`https://www.pcso.gov.ph/SearchLottoResult.aspx` — an ASP.NET WebForms page, not an API.
The parser (`src/omniscience/ingestion/pcso.py`) performs the date-range search, extracts the
results table (`LOTTO GAME | COMBINATIONS | DRAW DATE | JACKPOT | WINNERS`), keeps only
`Ultra Lotto 6/58`, and preserves the source URL and the raw page (`data/live/`, registered with
SHA-256 in the database). If the form fields or table headers change, it raises
`PCSOStructureError` and the dataset is left untouched. If the site refuses access (HTTP 403), the
failure is logged, the last verified dataset is kept, and pages saved from a browser can be
imported with `import-pcso-html`. The archive offered by the form starts in 2016.

### Storage (`data/processed/omniscience.sqlite`)
* `draws` — one row per draw: numbers in reported draw order and sorted, jackpot, winners,
  source, source URL, ingestion time, `verified_at` (confirmed by the official source), record hash.
* `audit_log` — every merge, conflict, correction and failed sync.
* `discrepancies` — conflicting records (stored record is never silently overwritten).
* `raw_snapshots` — every fetched page with its SHA-256.

### File input format
Any CSV/Excel/JSON/SQLite with a date column and either one combination column
(`08-15-23-34-45-56`, delimiter configurable) or six number columns (`n1…n6` auto-detected).
Example configuration entry:

```yaml
data:
  historical_files:
    - {path: data/historical/my_archive.csv, format: csv, date_column: draw_date,
       numbers_column: combination, numbers_delimiter: "-", official: false}
```

### Adding new observations
`sync` (or `monitor`) after each draw. Manual: append to a file and `ingest`, or `correct`.

**Automatic (recommended):** register a Windows scheduled task that runs
`monitor --once` one hour after every Tue/Fri/Sun 21:00 PHT draw (converted to local time),
retrying every 30 minutes for up to 6 hours until the new result is published, then re-running
`live` predictions:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1 -Unregister   # remove
```

## 6. Dashboard (UI) — everything without the command line

**Start it:** double-click **`Start OMNISCIENCE Dashboard.bat`** in the project folder. It starts a local
server (minimised window) and opens http://127.0.0.1:8658/ in your browser. Double-clicking again just
reopens the page. (Command-line equivalent: `.venv\Scripts\python -m omniscience ui`.)

**Results tab** — for any completed experiment: verdict, headline figures, the **candidate set for the
next draw** with validated vs fair probability, the 58-number board (hover for each number's profile),
ranked combinations, historical frequency vs the 95% chance band, model validation with confidence
intervals, reliability checks, randomness tests, recent official draws, ensemble weights and status.
Every chart has a table view; light/dark theme follows the system or the Theme button.

**Control centre tab** — replaces the CLI:

| Task | Where |
|---|---|
| See every run: finished / running / interrupted, stage progress, last activity | Analysis runs |
| **Resume an interrupted run** (PC restart, crash, stop) — finished stages and model backtests are reused; new draws that arrived meanwhile are excluded so the run stays consistent | Analysis runs → Resume |
| Stop a running analysis (resumable later) | Analysis runs → Stop |
| Start an analysis: mode, seed, parallel workers; official or synthetic test data | Start a new analysis |
| Check PCSO for new results · download an archive range · reconcile with official records (optionally apply) · validate data | Official results & data |
| Import a PCSO results page saved from the browser, or a CSV/Excel/JSON archive | Import data |
| Accept the official value / keep the stored value for discrepancies · manual audited correction | Discrepancies & corrections |
| Follow any job's live log, stop jobs | Background jobs |
| Scheduled-task status (read-only) | Automatic updates |
| Download the offline dashboard · stop the dashboard server | Export & dashboard |

Analyses and jobs run as detached background processes: closing the browser or stopping the dashboard
does not stop them, and the Control centre picks them up again when reopened. A run that was killed
(restart, power loss) shows as *interrupted* with a **Resume** button.

**Security:** the server listens on 127.0.0.1 only. Actions require a per-session token embedded in the
page and a local Host header, so other websites cannot trigger them; only whitelisted actions with
validated arguments can be started, and store changes go through the audited store API.

**Offline snapshot:** Control centre → *Download offline dashboard* (or `omniscience ui --export file.html`)
writes one HTML file with the selected experiment embedded; it opens without the server (read-only).

## 7. Outputs

* `predictions/<cutoff>_<experiment>.json` — meta (model version, dataset cutoff, timestamp,
  config fingerprint), verdict, per-number fields (probability, uniform probability, lift,
  historical/recent frequency, conditional probability given last draw, model range/agreement,
  stability, 95% interval of long-run rate, ensemble contributions, per-model probabilities,
  exploratory score), ranked combinations with validated and exploratory lift, match
  distribution of the top ticket, validation summary and limitations.
* `..._numbers.csv`, `..._combinations.csv` — tabular versions.
* `reports/<experiment>/REPORT_A…E.md` and `results.json` (everything).
* `models/registry.json` — champion/challenger history.

**Probability semantics.** "Probability" is always the validated ensemble estimate. When the
ensemble is exactly uniform (no model validated), the ordering of numbers/combinations follows a
clearly labelled *exploratory* consensus score with no demonstrated predictive value.

## 8. Configuration

* `config/settings.yaml` — game rules (1–58, 6 numbers, no replacement), draw schedule, official
  source, database, validation (tuning fraction, α, bootstrap), execution, paths.
* `config/model_config.yaml` — model parameters and search spaces, ensemble (learning rate,
  fixed share, uniform prior), promotion α, execution modes.

Every experiment stores a configuration snapshot, seed, data fingerprint and log in
`experiments/<id>/`.

## 9. Reproducibility

Same data fingerprint + configuration + `--seed` ⇒ identical results. All randomness is derived
from the master seed through `numpy.random.SeedSequence`.

## 10. Testing

```powershell
.venv\Scripts\python -m pytest -q
```

The suite (65 tests) covers configuration validation, every loader, validation rules, the audited
store (no silent overwrite, discrepancy handling, tamper detection), the PCSO parser (offline
fixtures, structure-change detection, HTTP 403 handling), the probability engine (exactness against
brute force), **causality of features and leak-freedom of every model**, statistics and multiple
testing, the randomness battery (calibrated on fair data, detects planted bias, not confounded),
the ensemble, the schedule, and an end-to-end pipeline run with resume.

Behavioural checks: `run-synthetic --kind biased|carryover` must report a signal;
`run-synthetic --kind uniform` must not.

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `OFFICIAL SOURCE UNAVAILABLE: HTTP 403` | PCSO's CDN refused the request. Retry later, or save the results page from a browser and run `import-pcso-html`. |
| `PCSO PAGE STRUCTURE CHANGED` | PCSO redesigned the page. Inspect the snapshot in `data/live/`, update `FIELD_PATTERNS` / `REQUIRED_HEADERS` in `ingestion/pcso.py`, add the page as a test fixture. |
| `cannot select start date` | Requested year not offered by the form (archive starts 2016). |
| `No valid draws available` | Run `fetch-pcso` or `ingest` first. |
| Long run interrupted | `run --mode <mode> --resume <experiment-id>` |
| Low-memory warning | Reduce `n_jobs`; expensive nonlinear statistics cap series at 1,200–1,500 points. |

See `docs/ARCHITECTURE.md` for the design.
