"""The rewind-and-retry experiment harness (slide 12), checked with the scripted model, plus its statistics."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import rewind_retry_experiment as exp  # noqa: E402
import summarize  # noqa: E402
from agent import DemoModel  # noqa: E402


class RetryHarness(unittest.IsolatedAsyncioTestCase):
    async def run_condition(self, condition):
        return await exp.run_trial(condition, DemoModel(), 0.0)

    async def test_no_rewind_double_books_and_prompt_shows_first_booking(self):
        r = await self.run_condition("no_rewind")
        self.assertEqual((r["holds_after_t1"], r["holds_after_recovery"], r["holds_after_t2"]), (1, 1, 2))
        self.assertTrue(r["double_booked"])
        self.assertEqual(r["t2"]["first_prompt"]["contents"], 5)

    async def test_rewind_only_double_books_with_a_clean_prompt(self):
        r = await self.run_condition("rewind_only")
        self.assertEqual((r["holds_after_t1"], r["holds_after_recovery"], r["holds_after_t2"]), (1, 1, 2))
        self.assertTrue(r["double_booked"])
        self.assertEqual(r["t2"]["first_prompt"]["contents"], 1)

    async def test_compensate_never_double_books(self):
        r = await self.run_condition("compensate")
        self.assertEqual((r["holds_after_t1"], r["holds_after_recovery"], r["holds_after_t2"]), (1, 0, 1))
        self.assertFalse(r["double_booked"])


class Statistics(unittest.TestCase):
    def test_wilson_interval_matches_reported_bounds(self):
        lo, hi = summarize.wilson(0, 20)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.161, places=3)
        lo, hi = summarize.wilson(10, 10)
        self.assertAlmostEqual(lo, 0.722, places=3)

    def test_fisher_exact_matches_reported_p_values(self):
        self.assertAlmostEqual(summarize.fisher_two_sided(20, 0, 0, 20) / 1e-11, 1.45, places=2)
        self.assertEqual(summarize.fisher_two_sided(20, 0, 10, 0), 1.0)


if __name__ == "__main__":
    unittest.main()
