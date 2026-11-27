# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040104Z-quick-a5cc2b-d6967a`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-biased · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T04:01:04+00:00 · **Data fingerprint:** `d6967a918f8371c4` · **Config fingerprint:** `a5cc2bbdd757`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040104Z-quick-a5cc2b-d6967a/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040104Z-quick-a5cc2b-d6967a/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform",
    "markov",
    "frequency",
    "ewma"
  ],
  "weights": {
    "uniform": 0.2777596099582761,
    "markov": 0.18737291148216276,
    "frequency": 0.4521577577216974,
    "ewma": 0.08270972083786379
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
    "frequency": {
      "alpha": "auto"
    },
    "ewma": {
      "half_life": 100,
      "alpha": "auto"
    }
  }
}
```

## Computation log (resources by stage)

| Stage | Elapsed s | RSS MB | CPU % (proc) | Mem avail GB |
|---|---|---|---|---|
| analysis | 1.0000 | 124.2000 | 113.3000 | 0.9900 |
| tuning | 1.0700 | 133.2000 | 93.4000 | 0.9900 |
| backtest | 1.3300 | 138.9000 | 101.0000 | 0.9900 |
| ensemble | 1.7400 | 141.2000 | 100.4000 | 0.9800 |
| robustness | 1.7400 | 141.2000 | 0.0000 | 1.0000 |
| prediction | 1.8600 | 141.3000 | 97.9000 | 1.0000 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
