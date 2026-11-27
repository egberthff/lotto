# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040433Z-deep-a5cc2b-facd39`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-uniform · **Cutoff:** 2025-11-11 · **Mode:** deep · **Seed:** 658  
**Generated:** 2026-11-27T04:04:33+00:00 · **Data fingerprint:** `facd397316416100` · **Config fingerprint:** `a5cc2bbdd757`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode deep --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040433Z-deep-a5cc2b-facd39/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040433Z-deep-a5cc2b-facd39/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform",
    "markov",
    "gap_hazard"
  ],
  "weights": {
    "uniform": 0.5385437082310833,
    "markov": 0.2376196109191638,
    "gap_hazard": 0.22383668084975286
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
      "lag": 2,
      "alpha": 1000
    },
    "gap_hazard": {
      "max_gap": 20,
      "beta": 1500
    }
  }
}
```

## Computation log (resources by stage)

| Stage | Elapsed s | RSS MB | CPU % (proc) | Mem avail GB |
|---|---|---|---|---|
| analysis | 81.7000 | 126.6000 | 104.4000 | 0.8300 |
| tuning | 156.7800 | 169.9000 | 266.1000 | 0.6900 |
| backtest | 237.7900 | 177.4000 | 0.9000 | 1.4100 |
| ensemble | 247.9300 | 178.8000 | 100.0000 | 1.4200 |
| robustness | 910.0200 | 201.7000 | 179.0000 | 1.1200 |
| prediction | 916.1200 | 190.2000 | 159.1000 | 1.1300 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
