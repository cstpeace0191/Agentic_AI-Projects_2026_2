import tempfile
import unittest
from pathlib import Path

from memory import MemoryStore
from simulation import ContainerBallSimulation


class MemoryLayerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.temp_dir.name) / "test.db")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_idempotent_run_key(self):
        result = {
            "initial_score": 0.2,
            "best_score": 0.3,
            "accepted": 1,
            "rejected": 0,
            "attempts": 1,
            "round_diagnostics": []
        }

        first = self.store.save_run(
            4, 3, 3, result, run_key="same-run"
        )
        second = self.store.save_run(
            4, 3, 3, result, run_key="same-run"
        )

        self.assertEqual(first, second)
        self.assertEqual(len(self.store.recent_runs()), 1)

    def test_lessons_activate_after_minimum_trials(self):
        result = {
            "initial_score": 0.2,
            "best_score": 0.3,
            "accepted": 1,
            "rejected": 0,
            "attempts": 1,
            "round_diagnostics": [
                {
                    "selected_action": 2,
                    "result": "ACCEPTED",
                    "candidate_evaluations": [
                        {
                            "action": 2,
                            "objective_score": 0.3
                        }
                    ],
                    "evaluation": {
                        "current_objective": 0.2
                    }
                }
            ]
        }

        for index in range(4):
            self.store.save_run(
                4, 3, 3, result,
                run_key=f"run-{index}",
                layout_id="interleaved_4_3_3"
            )

        early_lessons = self.store.curate_lessons(
            4, 3, 3,
            layout_id="interleaved_4_3_3"
        )

        self.assertEqual(len(early_lessons), 1)
        self.assertEqual(early_lessons[0]["n_trials"], 4)
        self.assertEqual(early_lessons[0]["status"], "candidate")

        self.store.save_run(
            4, 3, 3, result,
            run_key="run-4",
            layout_id="interleaved_4_3_3"
        )

        lessons = self.store.curate_lessons(
            4, 3, 3,
            layout_id="interleaved_4_3_3"
        )

        self.assertEqual(len(lessons), 1)
        self.assertEqual(lessons[0]["n_trials"], 5)
        self.assertEqual(lessons[0]["n_improved"], 5)
        self.assertEqual(lessons[0]["status"], "active")

        self.assertEqual(
            self.store.recall_lessons(
                4, 3, 3,
                layout_id="block_by_weight"
            ),
            []
        )

    def test_simulation_state_round_trip(self):
        simulation = ContainerBallSimulation()
        simulation.add_balls(2, 1)
        simulation.shake(1)

        restored = ContainerBallSimulation.from_state(
            simulation.to_state()
        )

        self.assertTrue(
            (simulation.container_state == restored.container_state).all()
        )
        self.assertEqual(
            simulation.step_counter,
            restored.step_counter
        )


if __name__ == "__main__":
    unittest.main()
