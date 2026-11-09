# RUNBOOK — daily operations on the remote (GPU) PC

One session = the following loop. Everything runs detached (`tmux` on Path A; detached
process / scheduled task on Path B). Nothing of value lives in an interactive session.

## 0. One-time bring-up (Phase -1)

```bash
cd ~/research_2 && git pull
# Path A (WSL2):
bash scripts/bringup/run_all.sh
# Path B (native Windows):
powershell -File scripts/bringup/run_all.ps1
```

The script executes the decision tree (WSL classification → dxg/libcuda checks → Linux
driver purge → torch CUDA test → serve a model through an OpenAI-compatible endpoint →
measure tok/s), appends results between the MEASURED markers in `ops/ENVIRONMENT.md`,
and writes `ops/BRINGUP_LOG.md` + `ops/bringup_facts.json`. Re-running it is safe and
idempotent: it skips steps already marked passed.

**Exit criterion:** a served model answers a test prompt through the OpenAI-compatible
endpoint AND a CUDA tensor op completes inside the analysis environment. Do not start
Phase 1 until both hold.

## 1. Daily loop (after bring-up)

```bash
cd ~/research_2 && git pull
python -m src.ptc.serve_probe            # VRAM etiquette: need >= 70 GB free to run
python -m src.ptc.queue list            # show manifest state
tmux new -s sweep 'python -m src.ptc.orchestrator --plan plans/phase1_pilot.yaml' \
   2>&1 | tee -a logs/sweep_$(date +%F).log
```

Stop before leaving: `tmux` keeps it alive. A cron/Task-Scheduler job
(`scripts/queue_tick.sh` on Path A / `scripts/queue_tick.ps1` on Path B) advances the
queue and appends to `ops/STATUS.md` every 15 min without any session attached.

## 2. Resumability (proven at Phase 0 acceptance, mandatory thereafter)

- Every (model, benchmark, strategy, k, seed) cell is a manifest task with a JSON status:
  `pending | running | done | failed`.
- Each cell writes per-item JSONL: `results/raw/<bench>/<model>/<strategy>_k<k>_s<seed>.jsonl`.
  One JSON line per (item, sample); the orchestrator resumes by reading existing lines and
  skipping completed items. Killing mid-run loses nothing.
- **Kill test (Phase 0 acceptance):** start a run, `kill -9` it mid-cell, re-run the same
  command; the resumed run must produce byte-identical coverage (same items completed, no
  duplicate sampling beyond the interrupted item's in-flight batch) and the same accuracy.

## 3. Cost discipline

Before any plan runs: `python -m src.ptc.cost_estimator --plan plans/<x>.yaml --tok-s-per-sec
<measured>` → writes `plans/<x>_budget.md`. If projected hours exceed availability,
de-scope k>64 first. **The domain split is never de-scoped.**

## 4. Shared-GPU etiquette (mandatory, both paths)

- Probe free VRAM before every run (`python -m src.ptc.serve_probe`). < 70 GB free ⇒ queue
  the job, do not start it.
- Server launch is always capped at gpu-memory-utilization ≈ 0.80 (Path A) or
  `--ctx-size`+`-ngl` headroom (Path B).
- Long jobs: detached, manifest-driven, rotating logs, killable/resumable.

## 5. End-of-session / progress

Write `notes/YYYY-MM-DD_*.md` (dated, factual), update `queue/manifest.json` states, then:

```bash
git add -A && git commit -m "ops: progress <date>" && git push
```

The PI reads notes/ and ops/STATUS.md without attaching a remote session.

## 6. Backends

One flag: `backend: vllm | llama` in `configs/backends.yaml`. The orchestrator speaks the
same OpenAI-compatible client either way. On Path B all weights are GGUF
(Q4_K_M for 70B ≈ 40–43 GB; Q8_0/Q4 for students); record quantization in every result row.
