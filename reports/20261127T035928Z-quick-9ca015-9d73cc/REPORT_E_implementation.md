# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035928Z-quick-9ca015-9d73cc`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-carryover · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:28+00:00 · **Data fingerprint:** `9d73cccf586d4c97` · **Config fingerprint:** `9ca015a4e3df`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035928Z-quick-9ca015-9d73cc/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035928Z-quick-9ca015-9d73cc/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform",
    "markov",
    "gap_hazard"
  ],
  "weights": {
    "uniform": 0.017844004577894382,
    "markov": 0.008049446444836683,
    "gap_hazard": 0.9741065489772689
  },
  "params": {
    "learning_rate": 1.0,
    "share": 0.01,
    "uniform_prior": 0.5,
    "min_tuning_gain": 0.0
  },
  "models": {
    "uniform": {},
    "markov": {
      "lag": 1,
      "alpha": 200
    },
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
| analysis | 0.9900 | 124.3000 | 98.9000 | 1.1900 |
| tuning | 1.0700 | 133.4000 | 106.5000 | 1.1800 |
| backtest | 1.5800 | 138.5000 | 99.8000 | 1.1700 |
| ensemble | 1.9900 | 141.1000 | 99.9000 | 1.1700 |
| robustness | 1.9900 | 141.1000 | 0.0000 | 1.1700 |
| prediction | 2.1000 | 141.2000 | 112.6000 | 1.1700 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
