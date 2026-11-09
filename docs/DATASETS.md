# Benchmark Datasets — Version Pinning

Filled as datasets are downloaded **on the remote PC**. Every row must record the exact
revision hash / release tag / HuggingFace commit SHA at download time. `outcome:` is set
only by the download script.

## Process-heavy (H1)

| Dataset | Items | Source | Revision | Downloaded | Outcome |
|---|---|---|---|---|---|
| AIME 2024 | 30 | HF: `HuggingFaceH4/aime_2024` (or math-ai/aime2024) | TBD | — | pending |
| AIME 2025 | 30 | math-ai/AIME2025 | TBD | — | pending |
| MATH-500 | 500 | HuggingFaceH4/MATH-500 | TBD | — | pending |
| GPQA-Diamond | 198 | Idavidrein/gpqa (diamond split) | TBD | — | pending |
| HumanEval+ | 164 | EvalPlus (evalplus/humanevalplus) | TBD | — | pending |
| MBPP+ | 378 | EvalPlus (evalplus/mbppplus) | TBD | — | pending |
| BBH (27 subtasks, ≤20 items each) | ≤540 | lukaemon/bbh or suede/bbh | TBD | — | pending |

## Knowledge-recall (H2)

| Dataset | Items | Source | Revision | Downloaded | Outcome |
|---|---|---|---|---|---|
| SimpleQA | 433 | openai/SimpleQA | TBD | — | pending |
| TriviaQA (unfiltered, random 1k) | 1000 | mandarjoshi/trivia_qa `unfiltered.nocontext` | TBD | — | pending |
| Natural Questions (short answers, 1k) | 1000 | google-research-datasets/natural_questions | TBD | — | pending |
| MMLU-Pro knowledge subcats (history, law, biology) | TBD | TIGER-Lab/MMLU-Pro | TBD | — | pending |
| MMLU-Pro reasoning subcats (→ process) | TBD | TIGER-Lab/MMLU-Pro | TBD | — | pending |

Random subsets (TriviaQA, NQ): seed the selector with `seed=20260813` and commit the
committed item-id list under `data/benchmarks/<name>/items.json` so the subset is exactly
reproducible without re-downloading.

## Contamination control (mandatory)

- Verbatim-completion probes: per benchmark, present students the first ~50 characters of
  N=25 items and measure whether the model completes the canonical question text
  (perplexity gap against held-out paraphrases; canary-style scoring). Report per-model
  per-benchmark contamination scores in `results/contamination.csv`.
- Prefer recency-dated sets (AIME 2025) where possible; note publication dates of all
  models vs. datasets in the contamination table.
