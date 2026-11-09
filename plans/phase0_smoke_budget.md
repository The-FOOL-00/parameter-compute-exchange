# Projected budget for plans/phase0_smoke.yaml

Basis: smallest-student tok/s = 55.0; seeds = 1; note larger models run slower (scale by measured tok/s per model before Phase 2).

| model | bench | strat | k | proj tokens | proj GPU-hours |
|---|---|---|---|---|---|
| qwen2.5-1.5b | mock_aime | s1 | 16 | 56,000 | 0.28 |
| qwen2.5-1.5b | mock_aime | s2 | 4 | 14,000 | 0.07 |

**Total (lower bound, single-model tok/s basis): 0.4 GPU-hours**
