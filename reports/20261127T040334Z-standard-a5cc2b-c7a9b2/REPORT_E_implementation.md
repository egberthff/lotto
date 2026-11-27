# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040334Z-standard-a5cc2b-c7a9b2`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:03:34+00:00 · **Data fingerprint:** `c7a9b2090b93f56c` · **Config fingerprint:** `a5cc2bbdd757`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode standard --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040334Z-standard-a5cc2b-c7a9b2/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040334Z-standard-a5cc2b-c7a9b2/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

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
| analysis | 16.6700 | 126.3000 | 105.8000 | 0.6400 |
| tuning | 23.4800 | 140.9000 | 140.5000 | 0.6000 |
| backtest | 29.3700 | 146.6000 | 193.4000 | 0.6300 |
| ensemble | 36.8400 | 148.1000 | 99.9000 | 0.6300 |
| robustness | 37.8200 | 148.4000 | 99.5000 | 0.6400 |
| prediction | 38.3700 | 147.7000 | 135.5000 | 0.6500 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
