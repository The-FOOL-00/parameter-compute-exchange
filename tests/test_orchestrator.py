"""End-to-end pipeline test with a FAKE inference endpoint (no sockets, no GPU).

Proves, before the remote GPU box is ever touched:
  1. plan → manifest → sampling → extraction → scoring works end-to-end;
  2. the run is ITEM-LEVEL RESUMABLE: killing mid-cell and re-running reproduces
     the same completed coverage with no duplicate sampling;
  3. re-running a done cell is a no-op (idempotent).
This is the local half of the Phase 0 acceptance; the remote half repeats the
same test against the real 1.5B server (ops/RUNBOOK.md §0–2).
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.ptc.client import CompletionResult
from src.ptc import orchestrator as orch

REPO = Path(__file__).resolve().parents[1]


class FakeChatClient:
    """Deterministic fake endpoint: answers vary by (item, sample_seed) so
    seeds are distinguishable; a kill_after counter simulates a crash mid-run."""
    kill_after = None          # class knob set by tests
    calls = 0

    def __init__(self, base_url, model, **kw):
        self.model = model

    def chat(self, messages, max_tokens=2048, temperature=0.0, seed=None, **kw):
        cls = type(self)
        cls.calls += 1
        if cls.kill_after is not None and cls.calls > cls.kill_after:
            raise KeyboardInterrupt("simulated kill -9 mid-run")
        # deterministic per-seed sampling: seed mod 10 selects an answer candidate
        q = messages[0]["content"]
        correct = {"6*7": "42", "2+3": "5", "9*6": "54", "11*11": "121", "100/4": "25"}
        gold = next((v for k, v in correct.items() if k in q), "0")
        wrong = "1" if gold != "1" else "2"
        pick = gold if (seed or 0) % 3 != 0 else wrong   # seed==0 mod 3 → wrong sample
        return CompletionResult(text=f"reasoning... \\boxed{{{pick}}}",
                                completion_tokens=37, prompt_tokens=5, wall_seconds=0.05)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.workdir = Path(self.tmp.name)
        self.results = str(self.workdir / "results")
        self.manifest = str(self.workdir / "manifest.json")
        FakeChatClient.calls = 0
        FakeChatClient.kill_after = None

    def tearDown(self):
        self.tmp.cleanup()

    def patch_orch(self):
        return mock.patch.object(orch, "ChatClient", FakeChatClient)

    def run_plan(self):
        plan = orch.load_plan(str(REPO / "plans" / "phase0_smoke.yaml"))
        with self.patch_orch():
            manifest = orch.build_manifest(plan, self.manifest)
            for t in sorted(manifest.tasks.values(), key=lambda t: t["k"]):
                if t["status"] == "done":
                    continue
                model = next(m for m in plan["models"] if m["name"] == t["model"])
                cell = orch.find_cell(plan, t["benchmark"], t["strategy"])
                cell = dict(cell, k=t["k"])
                orch.run_cell(plan, model, t["benchmark"], cell, t["seed"],
                              manifest, self.results)
        # reload for assertions
        return json.loads(Path(self.manifest).read_text())

    def test_end_to_end_and_idempotent(self):
        tasks = self.run_plan()
        # 2 cells (s1 k=16, s2 k=4), 5 items each
        self.assertEqual(len(tasks), 2)
        s1 = next(t for t in tasks.values() if t["strategy"] == "s1")
        self.assertEqual(s1["status"], "done")
        self.assertEqual(s1["n_items_done"], 5)
        # majority vote across 16 samples per item: seeds cycle (mod 100003*i)
        # pick==gold when seed%3 != 0 → per-item answers vary; accuracy must be
        # derived from disk and stable
        acc1 = s1["summary"]["accuracy"]
        calls1 = FakeChatClient.calls
        # idempotency: full re-run must not sample anything new
        tasks2 = self.run_plan()
        s1b = next(t for t in tasks2.values() if t["strategy"] == "s1")
        self.assertEqual(FakeChatClient.calls, calls1)
        self.assertEqual(s1b["summary"]["accuracy"], acc1)

    def test_kill_and_resume_mid_cell(self):
        # cell order is k-ascending: the s2 (k=4) cell finishes first (10 calls),
        # then s1 (k=16) starts. Kill after 10 + 17 = 27 calls: item 1 of s1 is
        # safely on disk (16 samples), item 2 dies mid-sampling (nothing saved).
        FakeChatClient.kill_after = 10 + 17
        with self.assertRaises(KeyboardInterrupt):
            self.run_plan()
        partial = json.loads(Path(self.manifest).read_text())
        self.assertEqual(len(partial), 2)
        running = [t for t in partial.values() if t["status"] == "running"]
        self.assertTrue(running, "interrupted cell should still be marked running")
        # resume: finish everything; kill_after None now
        FakeChatClient.kill_after = None
        FakeChatClient.calls = 0
        tasks = self.run_plan()
        s1 = next(t for t in tasks.values() if t["strategy"] == "s1")
        self.assertEqual(s1["status"], "done")
        self.assertEqual(s1["n_items_done"], 5)
        # resumed run cost ONLY the missing samples: s2 was complete and is a
        # no-op; item 1 of s1 was on disk; items 2-5 resample (4x16). Exactly
        # 64 post-resume calls proves item-level resumability.
        self.assertEqual(FakeChatClient.calls, 4 * 16)
        # jsonl has exactly k lines per item (no duplicates anywhere)
        from src.ptc.manifest import raw_path
        p = raw_path(self.results, "mock_aime", "qwen2.5-1.5b", "s1", 16, 0)
        lines = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        self.assertEqual(len(lines), 5 * 16)
        per_item = {}
        for l in lines:
            per_item.setdefault(l["item_id"], 0)
            per_item[l["item_id"]] += 1
        self.assertTrue(all(c == 16 for c in per_item.values()))


if __name__ == "__main__":
    unittest.main()
