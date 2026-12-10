"""main.py's three scenarios (README table, slide 11)."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import main  # noqa: E402
from harness import run_main_scenario  # noqa: E402


class MainScenarios(unittest.IsolatedAsyncioTestCase):
    async def test_rewind_only_clears_session_but_keeps_hold(self):
        obs = await run_main_scenario(confirm_ok=False, compensate=False)
        self.assertEqual(obs.session_booking_id, "None")  # key kept, value None
        self.assertEqual(obs.ledger, ["held"])  # ADK never touches the ledger
        self.assertEqual((obs.events_stored, obs.events_live), (5, 0))  # rewind appends, hides everything
        self.assertEqual(obs.calls, ["rewind"])

    async def test_compensate_then_rewind_frees_the_room(self):
        obs = await run_main_scenario(confirm_ok=False, compensate=True)
        self.assertEqual(obs.session_booking_id, "None")
        self.assertEqual(obs.ledger, [])
        self.assertEqual((obs.events_stored, obs.events_live), (5, 0))
        self.assertEqual(obs.calls, ["cancel", "rewind"])  # cancel first, then rewind

    async def test_confirmed_keeps_id_and_booking(self):
        obs = await run_main_scenario(confirm_ok=True, compensate=True)
        self.assertEqual(obs.session_booking_id, "X")
        self.assertEqual(obs.ledger, ["confirmed"])
        self.assertEqual((obs.events_stored, obs.events_live), (4, 4))
        self.assertEqual(obs.calls, [])  # no cancel, no rewind on success

    async def test_cli_prints_expected_final_states(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            await main.main(None)
        finals = [line.strip() for line in out.getvalue().splitlines() if "최종 상태" in line]
        self.assertEqual(finals, [
            "최종 상태  세션 예약 ID 없음 · 활성 예약 1건",
            "최종 상태  세션 예약 ID 없음 · 활성 예약 0건",
            "최종 상태  세션 예약 ID 있음 · 활성 예약 1건",
        ])


if __name__ == "__main__":
    unittest.main()
