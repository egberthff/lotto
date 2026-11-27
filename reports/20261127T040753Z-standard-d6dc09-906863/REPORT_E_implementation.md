# REPORT E — FINAL ALGORITHM AND IMPLEMENTATION

**Project:** OMNISCIENCE v2.0.0 · **Experiment:** `20261127T040753Z-standard-d6dc09-906863`  
**Game:** Ultra Lotto 6/58 (6 distinct numbers from 1–58) · **Dataset:** official · **Cutoff:** 2026-11-24 · **Mode:** standard · **Seed:** 658  
**Generated:** 2026-11-27T04:07:53+00:00 · **Data fingerprint:** `90686332a898a9ee` · **Config fingerprint:** `d6dc094ebe76`

Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of this run.

## Reproduce this run

```
.venv\Scripts\python -m omniscience run --mode standard --seed 658
```

Configuration snapshot: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040753Z-standard-d6dc09-906863/config_snapshot.yaml`; log: `C:\Users\IT-SysDev\Desktop\lotto\experiments\20261127T040753Z-standard-d6dc09-906863/run.log`; checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.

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
| analysis | 18.3400 | 129.6000 | 105.7000 | 0.4600 |
| tuning | 24.4000 | 143.2000 | 124.1000 | 0.4500 |
| backtest | 29.2600 | 147.6000 | 10.6000 | 0.6600 |
| ensemble | 35.9200 | 151.0000 | 100.0000 | 0.8600 |
| robustness | 36.9100 | 151.6000 | 98.7000 | 0.8700 |
| prediction | 37.4800 | 149.3000 | 176.3000 | 0.8600 |

System: {"python": "3.13.0", "platform": "Windows-10-10.0.19045-SP0", "cpu_count": 12, "memory_total_gb": 7.7}

## Prediction output format

`predictions/<cutoff>_<experiment>.json` (full structure) and `..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.
