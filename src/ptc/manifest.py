"""Manifest-driven task queue with idempotent, resumable per-item state.

Design: `queue/manifest.json` holds every cell (model × benchmark × strategy ×
k × seed) with status pending/running/done/failed. Raw generations land in
per-cell JSONL files, one line per (item, sample); resume = read existing
lines, skip finished items, continue. Kill-safe at any moment.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Optional

STATUSES = ("pending", "running", "done", "failed")


def cell_id(model: str, benchmark: str, strategy: str, k: int, seed: int) -> str:
    raw = f"{model}|{benchmark}|{strategy}|k={k}|seed={seed}"
    return hashlib.sha1(raw.encode()).hexdigest()[:12], raw


def raw_path(results_dir: str, benchmark: str, model: str, strategy: str, k: int, seed: int) -> Path:
    safe_model = model.replace("/", "__")
    return Path(results_dir) / "raw" / benchmark / safe_model / f"{strategy}_k{k}_s{seed}.jsonl"


class Manifest:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self.tasks = json.loads(self.path.read_text())
        else:
            self.tasks = {}

    def add(self, model, benchmark, strategy, k, seed, meta: Optional[dict] = None) -> str:
        cid, raw = cell_id(model, benchmark, strategy, k, seed)
        if cid not in self.tasks:
            self.tasks[cid] = {
                "id": cid, "raw": raw, "model": model, "benchmark": benchmark,
                "strategy": strategy, "k": k, "seed": seed,
                "status": "pending", "meta": meta or {},
                "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "updated": None, "n_items_done": 0, "n_items_total": 0,
            }
        else:
            self.tasks[cid]["meta"].update(meta or {})
        return cid

    def set_status(self, cid: str, status: str, **fields):
        assert status in STATUSES
        t = self.tasks[cid]
        t["status"] = status
        t["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        for k, v in fields.items():
            t[k] = v
        self._flush()

    def pending(self):
        return [t for t in self.tasks.values() if t["status"] in ("pending", "running")]

    def save(self):
        self._flush()

    def _flush(self):
        tmp = str(self.path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.tasks, f, indent=1, sort_keys=True)
        os.replace(tmp, self.path)


def load_done_items(path: Path) -> dict[int, list[dict]]:
    """Parse a raw JSONL cell file → {item_id: [records...]} for resumption."""
    done: dict[int, list[dict]] = {}
    if not path.exists():
        return done
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            done.setdefault(rec["item_id"], []).append(rec)
    return done


def append_records(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def sample_count_k(strategy: str, k: int, rounds: Optional[int] = None) -> int:
    """How many samples a cell consumes at most, for the cost estimator."""
    if strategy == "s1":
        return k
    if strategy == "s2":
        return k  # best-of-N worst case
    if strategy == "s3":
        return rounds if rounds else 4
    if strategy == "s4":
        return 1
    raise ValueError(strategy)
