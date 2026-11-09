"""Cost estimator: project tokens & GPU-hours for a plan before running anything.

Usage (with measured tok/s from ops/ENVIRONMENT.md):
  python -m src.ptc.cost_estimator --plan plans/phase1_pilot.yaml \
      --tok-s-per-sec 55 --out plans/phase1_pilot_budget.md
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import yaml

from .manifest import sample_count_k

REPO = Path(__file__).resolve().parents[2]


def estimate(plan: dict, tok_s: float, mean_gen_tokens: float | None = None):
    rows = []
    bench_sizes = {}
    for bench, cfg in plan["benchmarks"].items():
        import json
        items = json.loads((REPO / cfg["items"]).read_text(encoding="utf-8"))
        bench_sizes[bench] = len(items)
    for model in plan["models"]:
        for bench in plan["benchmarks"]:
            for cell in plan["cells"].get(bench, plan["cells"]["default"]):
                strat = cell["strategy"]
                ks = cell.get("k", cell.get("n", [1]))
                if not isinstance(ks, list):
                    ks = [ks]
                for k in ks:
                    n_samples = sample_count_k(strat, k, cell.get("rounds"))
                    per_q = bench_sizes[bench] * n_samples * n_seeds(plan) * \
                        (mean_gen_tokens or cell.get("mean_gen_tokens", 700))
                    hours = per_q / tok_s / 3600
                    rows.append({"model": model["name"], "benchmark": bench,
                                 "strategy": strat, "k": k,
                                 "queries_x_samples": bench_sizes[bench] * n_samples,
                                 "projected_tokens": per_q,
                                 "projected_gpu_hours": hours})
    return rows


def n_seeds(plan: dict) -> int:
    return len(plan.get("seeds", [0]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--tok-s-per-sec", type=float, required=True,
                    help="measured tok/s for the smallest student (bring-up)")
    ap.add_argument("--tok-s-scale", type=float, default=0.35,
                    help="tok/s scale factor for larger models, e.g. 70B≈ scale*base")
    ap.add_argument("--out")
    args = ap.parse_args()
    plan = yaml.safe_load(Path(args.plan).read_text(encoding="utf-8"))
    rows = estimate(plan, args.tok_s_per_sec)
    total = sum(r["projected_gpu_hours"] for r in rows)
    print(f"{'model':28s} {'bench':14s} {'strat':5s} {'k':>4} {'tokens':>12} {'hours':>8}")
    for r in rows:
        print(f"{r['model']:28s} {r['benchmark']:14s} {r['strategy']:5s} "
              f"{r['k']:>4} {r['projected_tokens']:>12,} {r['projected_gpu_hours']:>8.2f}")
    print(f"TOTAL (small-model tok/s basis): {total:.2f} GPU-hours")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("# Projected budget for " + args.plan + "\n\n")
            f.write(f"Basis: smallest-student tok/s = {args.tok_s_per_sec}; "
                    f"seeds = {n_seeds(plan)}; note larger models run slower "
                    f"(scale by measured tok/s per model before Phase 2).\n\n")
            f.write("| model | bench | strat | k | proj tokens | proj GPU-hours |\n")
            f.write("|---|---|---|---|---|---|\n")
            for r in rows:
                f.write(f"| {r['model']} | {r['benchmark']} | {r['strategy']} "
                        f"| {r['k']} | {r['projected_tokens']:,} "
                        f"| {r['projected_gpu_hours']:.2f} |\n")
            f.write(f"\n**Total (lower bound, single-model tok/s basis): {total:.1f} GPU-hours**\n")
        print("wrote", args.out)


if __name__ == "__main__":
    main()
