"""Fault injection (slide 10): each row of the table becomes an assertion."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import fault_injection as fi  # noqa: E402


class FaultInjection(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_raises_leaves_session_and_ledger_consistent(self):
        obs = await fi.cancel_raises()
        self.assertEqual(obs.error, "InjectedFault")
        self.assertEqual(obs.calls, ["cancel"])  # the run stops before rewind
        self.assertEqual((obs.session_booking_id, obs.ledger), ("X", ["held"]))

    async def test_rewind_raises_after_cancel_leaves_dangling_id_but_free_room(self):
        obs = await fi.rewind_raises_after_cancel()
        self.assertEqual(obs.calls, ["cancel", "rewind"])
        self.assertEqual((obs.session_booking_id, obs.ledger), ("X", []))

    async def test_reversed_order_with_failed_cancel_leaves_orphan_hold(self):
        obs = await fi.reversed_order_cancel_fails()
        self.assertEqual((obs.session_booking_id, obs.ledger), ("None", ["held"]))

    async def test_tool_timeout_after_write_is_never_cancelled(self):
        obs = await fi.tool_writes_then_times_out()
        self.assertEqual(obs.error, "TimeoutError")
        self.assertEqual(obs.calls, [])  # main.py never reaches its failure branch
        self.assertEqual((obs.session_booking_id, obs.ledger), ("absent", ["held"]))

    async def test_two_requests_for_one_slot_both_hold(self):
        bookings = await fi.two_requests_same_slot()
        self.assertEqual([b["status"] for b in bookings.values()], ["held", "held"])

    async def test_repeated_cancel_is_safe(self):
        self.assertEqual(await fi.repeated_cancel_is_safe(), 0)

    async def test_repeated_rewind_only_appends_one_event(self):
        (s1, l1, i1), (s2, l2, i2) = await fi.repeated_rewind_is_safe()
        self.assertEqual((s2, l2, i2), (s1 + 1, l1, i1))

    async def test_report_marks_every_row_as_matching_slide_10(self):
        text = fi.report(await fi.collect())
        self.assertNotIn("✗", text)


if __name__ == "__main__":
    unittest.main()
