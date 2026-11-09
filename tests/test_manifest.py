"""Manifest + resumable JSONL tests (no network, no GPU)."""
import json
import tempfile
import unittest
from pathlib import Path

from src.ptc.manifest import (Manifest, append_records, cell_id, load_done_items,
                              raw_path, sample_count_k)


class ManifestTests(unittest.TestCase):
    def test_add_is_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            m = Manifest(str(Path(d) / "manifest.json"))
            a = m.add("m", "b", "s1", 16, 0)
            b = m.add("m", "b", "s1", 16, 0)
            self.assertEqual(a, b)
            self.assertEqual(len(m.tasks), 1)
            m.set_status(a, "running", n_items_done=3)
            m2 = Manifest(str(Path(d) / "manifest.json"))
            self.assertEqual(m2.tasks[a]["status"], "running")
            self.assertEqual(m2.tasks[a]["n_items_done"], 3)

    def test_cell_id_stable(self):
        self.assertEqual(cell_id("m", "b", "s1", 16, 0)[0], cell_id("m", "b", "s1", 16, 0)[0])
        self.assertNotEqual(cell_id("m", "b", "s1", 16, 0)[0], cell_id("m", "b", "s1", 16, 1)[0])


class ResumeTests(unittest.TestCase):
    def test_load_done_and_append(self):
        with tempfile.TemporaryDirectory() as d:
            p = raw_path(d, "bench", "org/model", "s1", 16, 0)
            self.assertEqual(p.name, "s1_k16_s0.jsonl")
            self.assertIn("org__model", str(p))
            self.assertEqual(load_done_items(p), {})
            append_records(p, [{"item_id": 1, "answer": "42"}] * 4)
            done = load_done_items(p)
            self.assertEqual(len(done[1]), 4)

    def test_sample_count(self):
        self.assertEqual(sample_count_k("s1", 16), 16)
        self.assertEqual(sample_count_k("s2", 64), 64)
        self.assertEqual(sample_count_k("s3", 1, rounds=4), 4)
        self.assertEqual(sample_count_k("s4", 1), 1)


if __name__ == "__main__":
    unittest.main()
