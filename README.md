# The Parameter–Compute Exchange

*Where test-time compute substitutes for model scale, where it doesn't, and why.*

Pre-registered empirical study (see `docs/PREREGISTRATION.md` — frozen). Tests the
exchange rate ρ between parameters and test-time compute across process-heavy
(math/code/reasoning) and knowledge-recall domains, with a utilization mechanism
analysis on the student models.

## Repo layout

| Path | What |
|---|---|
| `docs/PREREGISTRATION.md` | Frozen hypotheses H1–H3, decision rules, stats protocol |
| `docs/DATASETS.md` | Benchmark suite + revision pinning (filled on download) |
| `docs/TRANSFER.md` | Remote-access / file-transfer policy (BINDING) |
| `ops/ENVIRONMENT.md` | Filled by the GPU box via `scripts/bringup/*` |
| `ops/RUNBOOK.md` | Daily loop, resumability, etiquette, resume procedures |
| `ops/STATUS.md` | Appended status; readable without attaching a remote session |
| `scripts/bringup/` | Phase -1 GPU bring-up decision tree (WSL / native Windows) |
| `scripts/queue_tick.*` | Unattended queue advancement (cron / Task Scheduler) |
| `src/ptc/` | Backend-agnostic orchestrator, strategies S1–S4, extractors, manifest, cost estimator |
| `prompts/prompts.yaml` | Prompt bank (draft-A; frozen before Phase 2 sweep) |
| `plans/` | YAML run plans + projected budgets (cost estimator output) |
| `tests/` | Local end-to-end + kill/resume proof (no GPU needed) |
| `analysis/` | Fits, bootstrap CIs, exchange-rate rho, figures (grows in Phase 4) |

## Quickstart (GPU box)

```bash
git clone <this repo> && cd research_2
bash scripts/bringup/run_all.sh        # Path A (WSL2) — see RUNBOOK for Path B
source .venv/bin/activate
python -m unittest discover -s tests  # 19 local tests must pass here too
python -m src.ptc.serve_probe         # VRAM etiquette gate
tmux new -s sweep 'python -m src.ptc.orchestrator --plan plans/phase1_pilot.yaml'
```

## Tests

```bash
python -m unittest discover -s tests
```
