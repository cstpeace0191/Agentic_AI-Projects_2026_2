"""saga/: store invariants, compensation order, validator rules, rollback, recovery, scenarios S1-S6."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "experiments")]

from saga import demo  # noqa: E402
from saga.agent import ROOMS, SAGA_REQUEST, SagaDemoModel, booking_request, normalize_room, normalize_time  # noqa: E402
from saga.app import SagaApp  # noqa: E402
from saga.coordinator import CompensationFailed, Coordinator, RollbackRefused  # noqa: E402
from saga.store import SlotTaken, Store  # noqa: E402


class StoreTests(unittest.TestCase):
    def store(self, **kw):
        s = Store(**kw)
        self.addCleanup(s.close)
        return s

    def test_hold_is_idempotent_per_request(self):
        s = self.store()
        a = s.hold("r1", "회의실 A", "15:00", 3)
        b = s.hold("r1", "회의실 B", "16:00", 2)  # same request id: returns the first hold
        self.assertEqual(a, b)
        self.assertEqual(len(s.bookings()), 1)

    def test_unique_index_refuses_second_active_hold(self):
        s = self.store()
        s.hold("r1", "회의실 A", "15:00", 3)
        with self.assertRaises(SlotTaken):
            s.hold("r2", "회의실 A", "15:00", 3)
        s.cancel("r1")  # a cancelled booking frees the slot
        self.assertEqual(s.hold("r2", "회의실 A", "15:00", 3)["status"], "held")

    def test_without_index_two_holds_and_audit_reports_it(self):
        s = self.store(enforce_unique=False)
        s.hold("r1", "회의실 A", "15:00", 3)
        s.hold("r2", "회의실 A", "15:00", 3)
        self.assertEqual(s.crowded_slots(), [("회의실 A", "15:00", 2)])
        self.assertEqual(Coordinator(s, ROOMS).audit(), ["2 active bookings for 회의실 A 15:00"])

    def test_every_operation_is_idempotent(self):
        s = self.store()
        s.hold("r1", "회의실 A", "15:00", 3)
        self.assertEqual([s.send_notice("r1"), s.send_notice("r1")], [True, False])
        self.assertEqual([s.retract_notice("r1"), s.retract_notice("r1")], [True, False])
        self.assertEqual([s.cancel("r1"), s.cancel("r1"), s.cancel("never")], [True, False, False])
        self.assertFalse(s.confirm("r1"))  # a cancelled hold cannot be confirmed

    def test_file_store_survives_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.db"
            s = Store(path)
            s.hold("r1", "회의실 A", "15:00", 3)
            s.log("r1", "reserve_room", "intent")
            s.close()
            again = Store(path)
            self.assertEqual(again.booking("r1")["status"], "held")
            self.assertEqual([r["kind"] for r in again.oplog()], ["intent"])
            again.close()


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.s = Store()
        self.addCleanup(self.s.close)
        self.c = Coordinator(self.s, ROOMS, ("09:00", "18:00"))

    def book(self, inv, room="회의실 A", time="15:00", n=3, notify=True):
        self.c.begin(inv, "reserve_room")
        self.s.hold(inv, room, time, n)
        self.c.done(inv, "reserve_room")
        if notify:
            self.c.begin(inv, "notify_attendees")
            self.s.send_notice(inv)
            self.c.done(inv, "notify_attendees")

    def test_plan_newest_request_first_and_notice_before_booking(self):
        self.book("r1")
        self.book("r2", room="회의실 B")
        self.assertEqual(self.c.plan(["r1", "r2"]), [("r2", "notify_attendees"), ("r2", "reserve_room"),
                                                     ("r1", "notify_attendees"), ("r1", "reserve_room")])

    def test_validator_rules(self):
        self.book("ok")
        self.assertEqual(self.c.validate("ok"), [])
        self.book("big", room="회의실 B", n=9)
        self.assertIn("exceed the capacity", self.c.validate("big")[0])
        self.book("late", room="회의실 B", time="19:00")
        self.assertIn("outside business hours", self.c.validate("late")[0])
        self.assertEqual(self.c.validate("missing"), ["no held booking for this request"])

    def test_validator_catches_double_booking_when_index_is_off(self):
        s = Store(enforce_unique=False)
        self.addCleanup(s.close)
        c = Coordinator(s, ROOMS)
        s.hold("r1", "회의실 A", "15:00", 3)
        s.hold("r2", "회의실 A", "15:00", 3)
        self.assertEqual(c.validate("r2"), ["1 other active booking(s) for 회의실 A 15:00"])

    def test_failed_confirmation_is_logged_and_not_applied(self):
        self.book("r1")
        self.assertEqual(self.c.confirm("r1", external_ok=False), ["the booking system refused the confirmation"])
        self.assertEqual(self.s.booking("r1")["status"], "held")

    def test_compensation_failure_is_retried_then_raised(self):
        self.book("r1")
        calls = []

        def flaky_cancel(inv):
            calls.append(inv)
            raise ConnectionError("down")

        self.c._undo["reserve_room"] = flaky_cancel
        with self.assertRaises(CompensationFailed):
            self.c.compensate(["r1"])
        self.assertEqual(len(calls), 3)  # retried `attempts` times
        self.assertEqual(self.s.notice("r1"), "retracted")  # the other compensation still ran
        self.assertEqual(self.s.booking("r1")["status"], "held")

    def test_compensation_stops_at_the_first_step_that_keeps_failing(self):
        self.book("r1")
        self.book("r2", room="회의실 B")
        real_retract = self.s.retract_notice

        def retract_down(inv):
            raise ConnectionError("notice API down")

        self.c._undo["notify_attendees"] = retract_down
        with self.assertRaises(CompensationFailed) as caught:
            self.c.compensate(["r1", "r2"])  # plan: r2 notice (fails) -> stop
        self.assertIn("3 later step(s) not undone", str(caught.exception))
        self.assertEqual(self.s.booking("r2")["status"], "held")  # its notice is still out, so the room stays held
        self.assertEqual([self.s.notice("r1"), self.s.booking("r1")["status"]], ["sent", "held"])
        self.c._undo["notify_attendees"] = real_retract  # notice API back: calling again resumes
        self.assertEqual(len(self.c.compensate(["r1", "r2"])), 4)
        self.assertEqual(self.c.leftovers(["r1", "r2"]), [])

    def test_validator_refuses_a_step_that_never_finished(self):
        self.c.begin("r1", "reserve_room")
        self.s.hold("r1", "회의실 A", "15:00", 3)  # written, but the tool never logged done
        self.assertEqual(self.c.validate("r1"), ["reserve_room never finished (intent logged, no done)"])
        self.c.done("r1", "reserve_room")
        self.assertEqual(self.c.validate("r1"), [])

    def test_recover_pending_cancels_intent_without_done(self):
        self.c.begin("r1", "reserve_room")
        self.s.hold("r1", "회의실 A", "15:00", 3)  # written, but the tool never logged done
        self.book("r2", room="회의실 B")  # finished normally: not touched
        done = self.c.recover_pending()
        self.assertEqual([(d["invocation_id"], d["action"], d["changed"]) for d in done],
                         [("r1", "cancel_booking", True)])
        self.assertEqual(self.s.booking("r2")["status"], "held")
        self.assertEqual(self.c.recover_pending(), [])  # nothing left open


class AppTests(unittest.IsolatedAsyncioTestCase):
    async def test_rollback_failure_does_not_rewind(self):
        async with SagaApp(Store(), SagaDemoModel()) as app:
            sid = await app.new_session()
            turn = await app.ask(sid, SAGA_REQUEST)

            def broken(inv):
                raise ConnectionError("booking API down")

            app.coord._undo["reserve_room"] = broken
            with self.assertRaises(CompensationFailed):
                await app.rollback(sid, turn.invocation_id)
            session = await app.session(sid)
            self.assertEqual(session.state["booking_id"], turn.invocation_id)  # still matches the ledger
            app.coord._undo["reserve_room"] = app.store.cancel  # booking API back: retry succeeds
            report = await app.rollback(sid, turn.invocation_id)
            self.assertTrue(report.rewound)
            self.assertEqual(demo.active(app.store), 0)

    async def test_turn_that_raised_is_rolled_back_not_confirmed(self):
        store = Store()
        real_hold = store.hold

        def hold_then_time_out(*args, **kwargs):
            real_hold(*args, **kwargs)  # the booking system wrote the hold ...
            raise TimeoutError("booking API timed out after the write")  # ... but the reply never arrived

        store.hold = hold_then_time_out
        async with SagaApp(store, SagaDemoModel()) as app:
            sid = await app.new_session()
            with demo.harness.quiet():
                turn = await app.ask(sid, SAGA_REQUEST)
            self.assertTrue(turn.error.startswith("TimeoutError"))
            outcome = await app.finish(sid, turn)
            self.assertFalse(outcome.confirmed)
            self.assertEqual(outcome.problems[0], "the request ended with an error (TimeoutError)")
            self.assertIn("reserve_room never finished (intent logged, no done)", outcome.problems)
            self.assertTrue(outcome.rollback.rewound)
            self.assertEqual([b["status"] for b in store.bookings()], ["cancelled"])

    async def test_rollback_refuses_unknown_target(self):
        async with SagaApp(Store(), SagaDemoModel()) as app:
            sid = await app.new_session()
            with self.assertRaises(RollbackRefused):
                await app.rollback(sid, "e-not-there")

    async def test_tool_parameters_and_normalisation(self):
        async with SagaApp(Store(), SagaDemoModel()) as app:
            decls = {t.name: t._get_declaration() for t in await app.agent.canonical_tools()}
        self.assertEqual(set(decls), {"check_availability", "reserve_room", "notify_attendees"})
        schema = decls["reserve_room"].parameters_json_schema  # tool_context is hidden from the model
        self.assertEqual(sorted(schema["properties"]), ["attendees", "room", "time"])
        self.assertEqual(schema["properties"]["attendees"]["type"], "integer")
        self.assertIsNone(decls["notify_attendees"].parameters_json_schema)
        self.assertEqual((normalize_room("회의실A"), normalize_room("B"), normalize_room("C")),
                         ("회의실 A", "회의실 B", None))
        self.assertEqual((normalize_time("9:30"), normalize_time("3시")), ("09:30", None))

    async def test_request_text_round_trips_through_demo_model(self):
        async with SagaApp(Store(), SagaDemoModel()) as app:
            turn = await app.ask(await app.new_session(), booking_request("회의실 B", "10:30", 7))
        self.assertEqual(turn.responses["reserve_room"]["room"], "회의실 B")
        self.assertEqual((turn.responses["reserve_room"]["time"], turn.responses["reserve_room"]["attendees"]),
                         ("10:30", 7))


class Scenarios(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)

    async def asyncTearDown(self):
        self._tmp.cleanup()

    async def test_s1_valid_request_is_confirmed(self):
        r = await demo.s1_confirm()
        self.assertEqual(r["calls"], ["reserve_room", "notify_attendees"])
        self.assertEqual((r["confirmed"], r["statuses"], r["notices"]), (True, ["confirmed"], 1))

    async def test_s2_validator_refuses_and_undoes_in_reverse(self):
        r = await demo.s2_validator_rollback()
        self.assertFalse(r["confirmed"])
        self.assertEqual(r["compensations"], ["retract_notice", "cancel_booking"])
        self.assertEqual((r["statuses"], r["notices"]), (["cancelled"], ["retracted"]))
        self.assertEqual((r["session_booking"], r["live_events"]), ("None", 0))

    async def test_s3_rollback_covers_later_requests(self):
        r = await demo.s3_multi_turn()
        self.assertEqual((r["saga"]["undone_requests"], r["saga"]["active"], r["saga"]["notices"]), (2, 0, 0))
        self.assertEqual((r["main_recipe"]["active"], r["main_recipe"]["notices"]), (1, 2))

    async def test_s4_database_refuses_double_booking(self):
        r = await demo.s4_same_slot()
        self.assertEqual((r["saga"]["results"], r["saga"]["active"]), (["held", "unavailable"], 1))
        self.assertEqual((r["saga_no_index"]["active"], r["main_dict"]["active"]), (2, 2))

    async def test_s5_state_survives_restart(self):
        r = await demo.s5_durable(self.folder)
        self.assertEqual((r["statuses"], r["notices"]), (["confirmed", "cancelled"], ["sent", "retracted"]))
        self.assertEqual(r["compensated_rows"], 2)

    async def test_s6_orphan_hold_recovered_after_restart(self):
        r = await demo.s6_timeout_recovery(self.folder)
        self.assertEqual((r["before"]["error"], r["before"]["active"]), ("TimeoutError", 1))
        self.assertEqual((r["after"]["compensations"], r["after"]["active"]), ([("cancel_booking", True)], 0))
        self.assertEqual((r["main"]["error"], r["main"]["holds"]), ("TimeoutError", 1))


class ExperimentConditions(unittest.IsolatedAsyncioTestCase):
    """experiments/saga_retry_experiment.py with the scripted model: the deterministic baseline."""

    async def test_each_condition_with_scripted_model(self):
        import saga_retry_experiment as exp
        expected = {  # (double booked, retry got own hold, stale turn-1 hold, clean retry, notices sent)
            "rewind_only": (True, True, True, False, 2),
            "told_failure": (True, True, True, False, 2),
            "unique_rewind_only": (False, False, True, False, 1),
            "saga_rollback": (False, True, False, True, 1),
        }
        for condition, want in expected.items():
            with self.subTest(condition):
                r = await exp.run_trial(condition, SagaDemoModel(), 0.0)
                self.assertTrue(r["t1_held"])
                got = (r["double_booked"], r["retry_got_hold"], r["stale_t1_hold"], r["clean_retry"],
                       r["after_t2"]["notices_sent"])
                self.assertEqual(got, want)
                # turn 1's notice is retracted only by the saga rollback; the derivation used for older
                # records (without t1_notice) must agree with the recorded field
                self.assertEqual(exp.stale_notice(r), condition != "saga_rollback")
                legacy = {**r, "after_t2": {k: v for k, v in r["after_t2"].items() if k != "t1_notice"}}
                self.assertEqual(exp.stale_notice(legacy), exp.stale_notice(r))
        r = await exp.run_trial("saga_rollback", SagaDemoModel(), 0.0)
        self.assertEqual(r["compensations"], ["retract_notice", "cancel_booking"])
        self.assertEqual(r["audit"], [])


if __name__ == "__main__":
    unittest.main()
