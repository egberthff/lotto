# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040020Z-quick-9ca015-d5f740`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:00:20+00:00 · **Data fingerprint:** `d5f740850fd7fb97` · **Config fingerprint:** `9ca015a4e3df`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040020Z-quick-9ca015-d5f740/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040020Z-quick-9ca015-d5f740/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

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
| analysis | 1.0100 | 125.7000 | 103.2000 | 0.9800 |
| tuning | 1.1100 | 134.5000 | 99.9000 | 0.9800 |
| backtest | 1.6000 | 140.2000 | 100.4000 | 0.9800 |
| ensemble | 1.9600 | 142.9000 | 101.9000 | 0.9500 |
| robustness | 1.9600 | 142.9000 | 0.0000 | 0.9500 |
| prediction | 2.0800 | 143.0000 | 97.8000 | 0.9600 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
