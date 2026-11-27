# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T035924Z-quick-9ca015-d6967a`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** SYNTHETIC-biased · **Cutoff:** 2024-08-02 · **Mode:** quick · **Seed:** 658  
**Generated:** 2026-11-27T03:59:24+00:00 · **Data fingerprint:** `d6967a918f8371c4` · **Config fingerprint:** `9ca015a4e3df`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode quick --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035924Z-quick-9ca015-d6967a/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T035924Z-quick-9ca015-d6967a/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

## Final ensemble specification

```json
{
  "eligible": [
    "uniform",
    "markov"
  ],
  "weights": {
    "uniform": 0.3206926590633889,
    "markov": 0.6793073409366112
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
    }
  }
}
```

## Computation log (resources by stage)

| Stage | Elapsed s | RSS MB | CPU % (proc) | Mem avail GB |
|---|---|---|---|---|
| analysis | 0.9900 | 125.9000 | 124.1000 | 1.2100 |
| tuning | 1.0600 | 133.5000 | 109.8000 | 1.1900 |
| backtest | 1.5500 | 138.9000 | 127.2000 | 1.2000 |
| ensemble | 1.9700 | 141.5000 | 101.9000 | 1.1800 |
| robustness | 1.9700 | 141.5000 | 0.0000 | 1.1800 |
| prediction | 2.0800 | 141.6000 | 97.5000 | 1.1700 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
