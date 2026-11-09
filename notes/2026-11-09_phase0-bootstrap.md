# 2026-11-09 — Phase 0 bootstrap (agent PC)

## Context

The A100 GPU box (DESKTOP-7HG45VQ) is remote; per docs/TRANSFER.md the agent operates
on the local PC and the GPU box executes queued scripts unattended via git. This
session bootstrapped the repository, the Phase -1 diagnostic, and the Phase 0
pipeline.

## Done

1. **Pre-registration frozen** (docs/PREREGISTRATION.md): H1–H3, decision rules,
   exchange-rate formalization, stats protocol, honesty rules.
2. **Docs**: DATASETS.md (version-pinning template), TRANSFER.md (binding file
   policy), ops/RUNBOOK.md (daily loop + resume), ops/ENVIRONMENT.md (template
   filled by remote), ops/STATUS.md.
3. **Phase -1 bring-up scripts** (scripts/bringup/): WSL2 decision tree
   (run_all.sh: dxg/libcuda checks → purge Linux NVIDIA drivers → torch CUDA tensor
   test as the ONLY authoritative test → serve smoke test → tok/s), plus Path B
   native-Windows equivalents (run_all.ps1, serve_smoke_test.ps1).
4. **Backend-agnostic pipeline** (src/ptc/): OpenAI-compatible client (injectable
   transport; identical for vLLM/llama-server), extractors (boxed/letter/short/
   exactish families) with normalization, strategies S1–S4 with honest token
   accounting (S2 samples incrementally, stops at first verified), manifest-driven
   resumable queue (item-level JSONL, kill-safe), cost estimator (plans/*_budget.md),
   VRAM etiquette probe.
5. **Local verification (no GPU needed): 19/19 tests pass**, including the
   kill-and-resume proof: kill mid-cell → resume misses only the in-flight item,
   zero duplicate rows, exactly 4×16 resumed calls accounted (see
   tests/test_orchestrator.py). Costs verified on phase0_smoke plan (0.35 GPU-h
   projection artifact).

## Not done / blockers

- GitHub remote not yet configured (user to create empty repo, then push).
- All Phase -1 execution and the real Phase 0 acceptance (1.5B served, S1 k=16 on
  AIME, kill/resume against the real server) must run on the GPU box per RUNBOOK §0.

## Next (on the GPU box)

1. `git pull` → `bash scripts/bringup/run_all.sh` → paste output facts (they append
   automatically) → commit → push.
2. Download benchmarks (DATASETS.md table) with revision hashes; extractor validation
   on 50 hand-checked items/benchmark.
3. Phase 0 acceptance: real 1.5B smoke run + kill/resume; then Phase 1 pilot plan is
   already written (plans/phase1_pilot.yaml).
