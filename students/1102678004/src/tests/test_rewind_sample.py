"""Replay of ADK's rewind_session sample (slide 7)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

import replay_rewind_sample as replay  # noqa: E402


class RewindSampleReplay(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.r = await replay.collect()

    async def test_state_and_artifact_go_back(self):
        b, a = self.r["before"], self.r["after"]
        self.assertEqual((b["color"], a["color"]), ("blue", "red"))
        self.assertEqual((b["file1"], a["file1"]), ("version2", "version1"))
        self.assertEqual(a["file1_versions"], b["file1_versions"] + 1)  # old content re-saved as a new version

    async def test_rewind_appends_and_hides_instead_of_deleting(self):
        b, a = self.r["before"], self.r["after"]
        self.assertEqual((b["stored"], b["live"]), (32, 32))
        self.assertEqual((a["stored"], a["live"]), (33, 16))

    async def test_next_prompt_drops_the_rewound_requests(self):
        sizes = self.r["prompt_sizes"]
        self.assertEqual((sizes[7], sizes[8]), (29, 17))  # request 8 vs request 9


if __name__ == "__main__":
    unittest.main()
