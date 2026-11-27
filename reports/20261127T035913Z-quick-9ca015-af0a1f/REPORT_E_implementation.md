# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035913Z-quick-9ca015-af0a1f`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2020-02-11 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:13+00:00 · **Data fingerprint:** `af0a1fd97a72d0ba` · **Config fingerprint:** `9ca015a4e3df`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035913Z-quick-9ca015-af0a1f/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035913Z-quick-9ca015-af0a1f/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform",
    "gap_hazard"
  ],
  "weights": {
    "uniform": 0.5856643811822209,
    "gap_hazard": 0.41433561881777914
  },
  "params": {
    "learning_rate": 1.0,
    "share": 0.01,
    "uniform_prior": 0.5,
    "min_tuning_gain": 0.0
  },
  "models": {
    "uniform": {},
    "gap_hazard": {
      "max_gap": 40,
      "beta": 300
    }
  }
}
```

## Computation log (resources by stage)

| Stage | Elapsed s | RSS MB | CPU % (proc) | Mem avail GB |
|---|---|---|---|---|
| analysis | 0.5900 | 124.6000 | 105.4000 | 1.2400 |
| tuning | 0.6300 | 128.9000 | 79.7000 | 1.2300 |
| backtest | 0.8300 | 131.3000 | 100.4000 | 1.2300 |
| ensemble | 1.0300 | 133.5000 | 95.6000 | 1.2100 |
| robustness | 1.0300 | 133.5000 | 0.0000 | 1.2100 |
| prediction | 1.1400 | 133.6000 | 98.6000 | 1.2100 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
