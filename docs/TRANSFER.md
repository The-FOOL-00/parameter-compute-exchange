# Data Transfer Policy (BINDING)

This machine (`research_2` repository host) is the **agent side**. The GPU machine
(DESKTOP-7HG45VQ, A100 80GB, 10.9 TB data drive) is the **remote side**, reached only via
AnyDesk/UltraViewer by a human. Sessions lag and can drop at any moment.

## Rules

1. **Never transfer large files through desktop-sharing tools.** Model weights, datasets,
   and result binaries must NEVER go through AnyDesk file transfer or Wormhole. Everything
   large is downloaded **directly on the remote PC**: HF weights via
   `huggingface-cli download` (resumable; `HF_ENDPOINT=https://hf-mirror.com` if throttled,
   or `aria2c`), datasets via their standard scripts. The 10.9 TB drive exists so nothing
   needs to travel.
2. **Only small artifacts cross the link.** Prompts, code, configs, manifests, notes,
   figures, LaTeX, and the paper PDF (KB–MB) travel via git. Nothing else.
3. **Git is the canonical sync channel.** This repo. The user edits/reviews locally and
   pushes; the remote pulls, executes queued scripts, and commits results, logs,
   manifests, and notes back. Never sync by pasting large files through chat or clipboard.
4. **The remote executes unattended.** All remote jobs run inside `tmux` (Path A/WSL) or as
   detached background processes (Path B/native Windows), manifest-driven and resumable.
   A scheduled task (cron / Task Scheduler) advances the run queue and appends to
   `ops/STATUS.md`, so overnight progress continues with no remote session attached.
5. **Nothing of value lives in an interactive session.** Every result is written to disk
   and committed before the session that produced it is considered finished.

## Exceptions

- `results/raw/` sampled generations: commit only JSONL summaries needed for analysis if
  they exceed ~50 MB total; full raw generations stay on the remote's 10.9 TB drive
  (recorded in `results/ARTIFACT_INDEX.md` so any figure can be traced back).
- Model weights: never committed, never transported. All are public HF repos; recorded by
  repo id + revision hash in `docs/DATASETS.md` / `ops/ENVIRONMENT.md`.
