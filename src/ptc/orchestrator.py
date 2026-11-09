"""Planner/executor: builds and runs manifest-driven, resumable sweeps.

CLI (repo root):
  python -m src.ptc.orchestrator --plan plans/phase1_pilot.yaml          # run pending cells
  python -m src.ptc.orchestrator --plan plans/phase1_pilot.yaml --list   # show state only

Plans are YAML: models (base_url + active_params), benchmarks (items file +
gold + answer family + verifier), cells (strategy / k list / rounds), seeds.

Execution order rules (cheap benchmarks first, small students first) come from
plan `order:`; resumption is automatic at the item level: existing JSONL lines
are skipped, so kill -9 at any point loses nothing.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import yaml

from .client import ChatClient
from .extract import answers_equal
from .manifest import (Manifest, append_records, cell_id, load_done_items,
                       raw_path, sample_count_k)
from .strategies import (SampleRecord, flops, record_score,
                          s1_self_consistency, s2_best_of_n, s3_self_refine,
                          s4_budget_forcing)

REPO = Path(__file__).resolve().parents[2]


def load_plan(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_manifest(plan: dict, manifest_path: str) -> Manifest:
    m = Manifest(manifest_path)
    for model in plan["models"]:
        for bench, bench_cfg in plan["benchmarks"].items():
            for cell in plan["cells"].get(bench, plan["cells"]["default"]):
                strat = cell["strategy"]
                ks = cell.get("k", cell.get("n", [1]))
                if not isinstance(ks, list):
                    ks = [ks]
                for k in ks:
                    for seed in plan.get("seeds", [0]):
                        m.add(model["name"], bench, strat, k, seed, meta={
                            "model_active_params": model.get("active_params"),
                            "bench_family": bench_cfg.get("family")})
    m.save()
    return m


def build_messages(prompt_template: str, item: dict) -> list[dict]:
    content = prompt_template
    for key, val in item.items():
        content = content.replace("{" + key + "}", str(val))
    return [{"role": "user", "content": content}]


def make_exact_verifier(gold: str):
    def verifier(ans, rec):
        return bool(ans is not None and answers_equal(ans, gold))
    return verifier


def run_cell(plan: dict, model: dict, bench: str, cell: dict, seed: int,
             manifest: Manifest, results_dir: str) -> dict:
    bench_cfg = plan["benchmarks"][bench]
    client = ChatClient(base_url=model["base_url"],
                        model=model.get("serve_name", model["name"]))
    strat = cell["strategy"]
    k = cell.get("k", cell.get("n", 1))
    if isinstance(k, list):
        k = k[0]
    family = bench_cfg["family"]
    prompt_template = bench_cfg["prompt"]
    max_tokens = cell.get("max_tokens", bench_cfg.get("max_tokens", 2048))
    verifier_name = bench_cfg.get("verifier")

    items = json.loads((REPO / bench_cfg["items"]).read_text(encoding="utf-8"))
    p = raw_path(results_dir, bench, model["name"], strat, k, seed)
    done = load_done_items(p)
    cid, _raw = cell_id(model["name"], bench, strat, k, seed)
    manifest.set_status(cid, "running", n_items_total=len(items))

    need = sample_count_k(strat, k, cell.get("rounds"))
    n_done = 0
    for item in items:
        iid = item.get("id", item.get("index"))
        prev = done.get(iid, [])
        complete = (len(prev) >= need) or (strat in ("s2", "s3")
                                           and any(r.get("verified") for r in prev))
        if complete:
            n_done += 1
            continue
        msgs = build_messages(prompt_template, item)
        verifier = (make_exact_verifier(item["gold"])
                    if verifier_name == "exact" else lambda a, r: False)
        if strat == "s1":
            recs = s1_self_consistency(client, msgs, k=k, family=family,
                                       max_tokens=max_tokens, seed=seed,
                                       temperature=cell.get("temperature", 0.7))
        elif strat == "s2":
            recs = s2_best_of_n(client, msgs, n=k, family=family,
                                verifier=verifier,
                                max_tokens=max_tokens, seed=seed)
        elif strat == "s3":
            recs = s3_self_refine(client, msgs, rounds=cell.get("rounds", 4),
                                  family=family, verifier=verifier,
                                  max_tokens=max_tokens, seed=seed,
                                  temperature=cell.get("temperature", 0.0))
        elif strat == "s4":
            recs = s4_budget_forcing(client, msgs, thinking_tokens=max_tokens,
                                     family=family, max_tokens=max_tokens,
                                     seed=seed, template=cell.get("reasoning_template"))
        else:
            raise ValueError(f"unknown strategy {strat}")
        append_records(p, [{
            "item_id": iid, "item_gold": item["gold"],
            "sample_idx": r.sample_idx, "text": r.text, "answer": r.answer,
            "completion_tokens": r.completion_tokens,
            "wall_seconds": r.wall_seconds, "verified": r.verified,
            "round_idx": r.round_idx,
            "model": model["name"], "benchmark": bench,
            "strategy": strat, "k": k, "seed": seed,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        } for r in recs])
        n_done += 1
        if n_done % 5 == 0 or n_done == len(items):
            manifest.set_status(cid, "running", n_items_done=n_done)

    # score the whole cell from disk only (resumption-safe: recompute never
    # depends on in-memory state)
    final = load_done_items(p)
    correct = n_items = 0
    toks = wall = 0
    for item in items:
        iid = item.get("id", item.get("index"))
        recs = final.get(iid, [])
        if not recs:
            continue
        n_items += 1
        parsed = [SampleRecord(**{kk: r[kk] for kk in (
            "sample_idx", "text", "answer", "completion_tokens",
            "wall_seconds", "verified", "round_idx")}) for r in recs]
        c, t, w = record_score(parsed, item["gold"], strat, k)
        correct += c
        toks += t
        wall += w
    summary = {
        "model": model["name"], "benchmark": bench, "strategy": strat,
        "k": k, "seed": seed, "n_items": n_items,
        "accuracy": correct / max(n_items, 1),
        "tokens_per_query_mean": toks / max(n_items, 1),
        "wall_seconds_mean": wall / max(n_items, 1),
        "flops_estimate": flops(float(model.get("active_params", 0)), toks),
        "verifier": verifier_name,
        "backend": model.get("backend", "unknown"),
        "quantization": model.get("quantization", "n/a"),
    }
    manifest.set_status(cid, "done", n_items_done=n_done, summary=summary)
    return summary


def find_cell(plan: dict, bench: str, strat: str) -> dict:
    for c in plan["cells"].get(bench, plan["cells"]["default"]):
        if c["strategy"] == strat:
            return c
    return {"strategy": strat, "k": 1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--manifest", default="queue/manifest.json")
    ap.add_argument("--results-dir", default="results")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    plan = load_plan(args.plan)
    manifest = build_manifest(plan, args.manifest)
    if args.list:
        for t in manifest.tasks.values():
            print(f"{t['id']}  {t['status']:8s} {t['raw']}  "
                  f"items {t['n_items_done']}/{t['n_items_total']}")
        return
    order = plan.get("order", [])
    tasks = sorted(manifest.tasks.values(),
                   key=lambda t: (order.index(t["benchmark"]) if t["benchmark"] in order else 99,
                                   t["k"], t["seed"]))
    for t in tasks:
        if t["status"] == "done":
            continue
        model = next(m for m in plan["models"] if m["name"] == t["model"])
        cell = find_cell(plan, t["benchmark"], t["strategy"])
        cell = dict(cell)
        cell["k"] = t["k"]
        print(f"[orchestrator] running {t['raw']} ({t['id']})", flush=True)
        summary = run_cell(plan, model, t["benchmark"], cell, t["seed"],
                           manifest, args.results_dir)
        print(f"[orchestrator] done: acc={summary['accuracy']:.3f} "
              f"tok/q={summary['tokens_per_query_mean']:.0f}", flush=True)


if __name__ == "__main__":
    main()
