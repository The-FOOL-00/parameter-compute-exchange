# Pre-Registration — *The Parameter–Compute Exchange*

**Status:** FROZEN as of Phase 0 close (2026-11-09). This file MUST NOT be modified after data
collection begins. Any deviation discovered mid-study is recorded verbatim in the
"Deviations" appendix of the manuscript, never by editing this file.

## Study title (working)

*The Parameter–Compute Exchange: Where Test-Time Compute Substitutes for Model Scale,
Where It Doesn't, and Why.*

## Core question

LLM capability is an allocation over (parameters, training data, distillation, test-time
compute). This study measures the empirical **exchange rate between parameters and
test-time compute**: can a model at 1/N the parameters of a large reference model match it
on a benchmark with N× (or less) test-time compute? Is the exchange rate stable across
domains, and does it **break down in knowledge-recall domains**? Does the small model's
**per-parameter utilization** modulate how efficiently it converts test-time compute into
accuracy?

We are not trying to prove a favored outcome. Negative and boundary results are first-class
findings. The value of this study is the mapped law and its mechanism, not a leaderboard win.

## Hypotheses

- **H1 (process substitution):** In process-heavy domains (math, code, logical reasoning),
  models at 1/N parameters can match a ≥10× larger reference model with substantially less
  than N× test-time compute (log-scaling returns; exchange rate is favorable).
- **H2 (knowledge collapse):** In knowledge-recall domains (factual QA, long-tail knowledge),
  the exchange is weak or absent: test-time compute cannot substitute for stored parameters,
  because sampling more often cannot create knowledge the model lacks.
- **H3 (utilization mechanism):** Across small models of equal size, higher per-parameter
  utilization (lower dead-unit fraction, higher effective dimension / effective rank)
  predicts higher conversion efficiency (accuracy gain per unit of test-time compute).

## Primary outcomes

1. Per-benchmark iso-capability curves (accuracy vs. generated tokens per query).
2. Fitted exchange rate ρ per domain.
3. The process-vs-knowledge contrast (H1 vs H2).
4. The utilization→conversion regression (H3).

## Formalization of the exchange rate

Per benchmark, fit:

- `accuracy = a + b·log(T)` (log model)
- `accuracy = a + b·(1 − exp(−c·T))` (saturating model)

model-select by AIC. Define

```
ρ = T_small(needed to match big@T=base) / (N_big / N_small)
```

i.e., tokens a small model must spend per unit of parameter deficit. Report ρ per domain
with CIs. H1 claims ρ < 1 in process domains; H2 predicts ρ → ∞ or non-attainment in
knowledge domains.

## Model roster

Students (all open-weight, served locally):

| Model | Role |
|---|---|
| Qwen2.5-1.5B-Instruct | student, Qwen family |
| Qwen2.5-3B-Instruct | student, Qwen family |
| Qwen2.5-7B-Instruct | student, Qwen family |
| Llama-3.1-8B-Instruct | student, family diversity for H3 |
| DeepSeek-R1-DDistill-Qwen-1.5B | student, reasoning-distilled (essential for H1) |
| DeepSeek-R1-Distill-Qwen-7B | student, reasoning-distilled |
| Phi-3.5-mini (or Phi-4-mini if VRAM allows) | student, family diversity for H3 |

Reference (the big side of the exchange):

- Primary local reference: 70B-class at 4-bit (Qwen2.5-72B-Instruct or Llama-3.3-70B-Instruct),
  fitting the A100 80 GB.
- Secondary: a 32B model if 70B throughput proves limiting.
- Optional upper reference: one frontier API model, read-only, clearly labeled external.

Serving: bf16 via vLLM on Path A (WSL2); GGUF (Q4_K_M for the 70B, Q8_0/Q4 for students)
via llama.cpp `llama-server` on Path B (native Windows). The backend is a config flag;
client code is identical.

## Benchmarks (the domain split is the design)

Process-heavy (H1): AIME 2024 (30 items), AIME 2025, MATH-500, GPQA-Diamond (198),
HumanEval+ / MBPP+ (EvalPlus), BBH (27-subtask subset, cap 20 items/subtask).

Knowledge-recall (H2): SimpleQA (433), TriviaQA (unfiltered, 1,000-item random subset),
Natural Questions (short answers, 1,000-item subset), MMLU-Pro knowledge-heavy
subcategories (history, law, biology; explicitly separated from reasoning subcategories,
which go to process).

Revision hashes and exact splits: `docs/DATASETS.md`.

## Test-time compute strategies (the knob)

Budget T = generated tokens per query, recorded per query.

- **S1 — self-consistency:** k ∈ {1, 4, 16, 64, 256} samples at temperature 0.7,
  majority vote. (256 capped by the cost estimator.)
- **S2 — best-of-N with verifier:** math → exact-match checker; code → unit tests
  (EvalPlus harness). First verified solution among N. Report S1 (verifier-free) and S2
  side by side.
- **S3 — self-refinement:** answer→critique→revise, ≤ r rounds, early stop on verifier success.
- **S4 — extended reasoning / budget forcing:** R1-distill students; max thinking tokens
  ∈ {2k, 8k, 32k}; measure accuracy vs realized generated tokens.

## The three comparisons

Per student–reference pair and benchmark:

- **C1 (headline):** small model escalated vs. reference at greedy/single-pass.
- **C2 (pure law):** matched *total* compute per query. The scientifically clean claim;
  only C2-backed claims go in the paper's main text.
- **C3 (deployment reality):** matched wall-clock seconds on the A100.

All three are reported; their disagreement is a finding.

## Statistical protocol (pre-committed)

- 3 sampling seeds per (model, benchmark, strategy, k); report mean + 95% CI.
- Item-level bootstrap (1,000 resamples) for accuracy CIs.
- Paired tests (McNemar / permutation) on identical items for student-vs-reference deltas.
- Regressions with item random effects where feasible; curve model selection by AIC.
- Holm correction across benchmarks within each hypothesis family.
- α = 0.05, two-sided. No post-hoc benchmark dropping.

## Decision rules (pre-committed)

- If H1 and H2 both fail (no domain difference), the paper becomes "compute-optimal
  inference boundary conditions" — still publishable; report honestly.
- If H3 fails, it is a null-result subsection, not a deleted section.
- If variance across seeds swamps effects, report CIs and stop the sweep escalation early.
- De-scope order under GPU shortage: k > 64 first; **the domain split is never cut.**

## Honesty rules

1. Prompts calibrated on held-out items only; frozen verbatim before the sweep.
2. Never escalate k beyond pre-planned budgets because results trend the wrong way.
3. Answer extraction validated on 50 hand-checked items per benchmark before any accuracy
   number is trusted.
4. Wall-clock, backend, and quantization are reported as deployment facts.
5. Contamination analysis is mandatory, not optional.
6. All figures regenerate from raw results by script (`make paper`).

## Utilization mechanism (Phase 3, H3)

Fixed 2,000-item probe set balanced across domains, per student model:

- Dead-unit fraction: MLP intermediate activations + attention heads with near-zero firing
  rate (forward hooks).
- Effective rank of hidden-state matrices per layer (participation ratio of singular values).
- Effective dimension à la Abbas et al.: diagonal empirical Fisher
  `F_ii = E[(∂log p(y|x)/∂θ_i)²]`, normalized effective dimension; gradient-norm distributions.
- Regression: conversion efficiency (per-student accuracy gain per log token, Phase 2)
  against utilization metrics, family-controlled, standardized coefficients with CIs.
