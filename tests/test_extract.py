"""Unit tests for extract.py — the #1 silent killer of this kind of study."""
import unittest

from src.ptc.extract import (answers_equal, extract, extract_boxed,
                             extract_letter, extract_short, last_boxed,
                             majority_vote, normalize_number)


class BoxedTests(unittest.TestCase):
    def test_last_boxed_simple(self):
        self.assertEqual(last_boxed(r"blah \boxed{42} more \boxed{7}"), "7")

    def test_last_boxed_nested(self):
        self.assertEqual(last_boxed(r"\boxed{\frac{1}{2}}"), r"\frac{1}{2}")

    def test_extract_boxed_normalizes(self):
        self.assertEqual(extract_boxed("Final: \\boxed{1,000}"), "1000")
        self.assertEqual(extract_boxed("nothing here"), None)
        self.assertEqual(extract_boxed("the final answer is 72."), "72")

    def test_aime_tail_integer(self):
        self.assertEqual(extract_boxed("...so the answer is \\boxed{07}"), "7")
        self.assertEqual(extract_boxed("Thus, 053 people."), "53")

    def test_answers_equal_money_commas(self):
        self.assertTrue(answers_equal("$1,000.00", "1000"))
        self.assertTrue(answers_equal("3.0", "3"))
        self.assertFalse(answers_equal(None, "42"))
        self.assertFalse(answers_equal("42", "43"))


class LetterTests(unittest.TestCase):
    def test_letter_from_phrase(self):
        self.assertEqual(extract_letter("I think the answer is C."), "C")
        self.assertEqual(extract_letter("correct answer: (a)"), "A")

    def test_letter_first_line(self):
        self.assertEqual(extract_letter("Reasoning...\n\nB"), "B")

    def test_letter_none(self):
        self.assertIsNone(extract_letter("I do not know."))


class ShortTests(unittest.TestCase):
    def test_final_answer_line(self):
        self.assertEqual(extract_short("some reasoning\nFinal answer: Paris"), "Paris")

    def test_short_last_nonempty_line(self):
        self.assertEqual(extract_short("reason\n\nParis.\n"), "Paris")


class VoteTests(unittest.TestCase):
    def test_majority_tie_first_encounter(self):
        self.assertEqual(majority_vote(["42", "5", "42", "5", "9"]), "42")

    def test_majority_ignores_none(self):
        self.assertEqual(majority_vote([None, None, "5", "5"]), "5")

    def test_majority_all_none(self):
        self.assertIsNone(majority_vote([None, None]))


if __name__ == "__main__":
    unittest.main()
