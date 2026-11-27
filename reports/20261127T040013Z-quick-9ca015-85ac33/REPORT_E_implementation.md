# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040013Z-quick-9ca015-85ac33`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:13+00:00 · **Data fingerprint:** `85ac3343d485f270` · **Config fingerprint:** `9ca015a4e3df`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040013Z-quick-9ca015-85ac33/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040013Z-quick-9ca015-85ac33/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform"
  ],
  "weights": {
    "uniform": 1.0
  },
  "params": {
    "learning_rate": 1.0,
    "share": 0.01,
    "uniform_prior": 0.5,
    "min_tuning_gain": 0.0
  },
  "models": {
    "uniform": {}
  }
}
```

## Computation log (resources by stage)

| Stage | Elapsed s | RSS MB | CPU % (proc) | Mem avail GB |
|---|---|---|---|---|
| analysis | 1.0500 | 125.1000 | 115.8000 | 0.9900 |
| tuning | 1.1200 | 133.4000 | 102.9000 | 0.9900 |
| backtest | 1.6100 | 138.8000 | 99.2000 | 1.0000 |
| ensemble | 1.9600 | 141.2000 | 102.5000 | 0.9900 |
| robustness | 1.9700 | 141.2000 | 0.0000 | 0.9900 |
| prediction | 2.0800 | 141.3000 | 97.3000 | 0.9700 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
