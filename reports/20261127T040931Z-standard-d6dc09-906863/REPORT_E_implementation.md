# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040931Z-standard-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:09:31+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode standard --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040931Z-standard-d6dc09-906863/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040931Z-standard-d6dc09-906863/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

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
| analysis | 22.6800 | 129.9000 | 101.4000 | 0.7700 |
| tuning | 23.5100 | 139.4000 | 42.8000 | 0.7400 |
| backtest | 23.6500 | 146.3000 | 58.8000 | 0.7200 |
| ensemble | 31.2700 | 149.0000 | 98.4000 | 0.7200 |
| robustness | 32.4800 | 149.8000 | 96.8000 | 0.6900 |
| prediction | 33.1600 | 149.4000 | 153.7000 | 0.7200 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
