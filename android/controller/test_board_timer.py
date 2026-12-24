from copy import deepcopy
from datetime import datetime
import unittest

from board_timer import Scheduler, ZONE, validate_plan_set

ON = {"power": True, "mode": "cool", "tempC": 26, "fan": "auto"}
PAIR = {"id": "overnight", "enabled": True, "repeat": "weekly", "weekdays": [5],
        "onTime": "23:00", "onTarget": ON, "offTime": "07:00"}


def stamp(s):
    return datetime.fromisoformat(s).replace(tzinfo=ZONE)


def snapshot(*plans):
    return {"schemaVersion": 1, "timeZone": "Asia/Shanghai", "plans": list(deepcopy(plans))}


class Tests(unittest.TestCase):
    def setUp(self):
        self.commits = []
        self.scheduler = Scheduler(self.commits.append)

    def at(self, x, **kwargs):
        return self.scheduler.tick(stamp(x), **kwargs)

    def test_friday_start_saturday_off_even_when_unselected(self):
        self.scheduler.apply(1, snapshot(PAIR))
        self.assertIsNone(self.at("2026-12-18T22:59:59"))
        on = self.at("2026-12-18T23:00:02")
        self.assertEqual((on["action"], on["target"]), ("on", ON))
        self.assertIsNone(self.at("2026-12-18T23:00:45"))
        self.at("2026-12-19T06:59:33")
        off = self.at("2026-12-19T07:00")
        self.assertEqual((off["action"], off["target"]), ("off", {"power": False}))
        self.assertIsNone(self.at("2026-12-20T06:59"))
        self.assertIsNone(self.at("2026-12-20T07:00"))

    def test_once_across_year_never_repeats(self):
        plan = {k: v for k, v in PAIR.items() if k != "weekdays"}
        plan.update(repeat="once", date="2026-12-31")
        self.scheduler.apply(1, snapshot(plan))
        self.at("2026-12-31T22:59")
        self.assertEqual(self.at("2026-12-31T23:00")["action"], "on")
        self.at("2027-01-01T06:59")
        self.assertEqual(self.at("2027-01-01T07:00")["action"], "off")
        self.at("2027-01-07T22:59")
        self.assertIsNone(self.at("2027-01-07T23:00"))

    def test_disabled_and_off_only(self):
        off = {"id":"off","repeat":"daily","enabled":True,"offTime":"23:00"}
        self.scheduler.apply(1, snapshot(dict(PAIR, enabled=False),off))
        self.at("2026-12-18T22:59")
        self.assertEqual(self.at("2026-12-18T23:00")["planId"], "off")
        self.at("2026-12-19T06:59")
        self.assertIsNone(self.at("2026-12-19T07:00"))

    def test_same_minute_rejected_atomically(self):
        on = dict(PAIR, repeat="weekly")
        off = {"id":"stop","repeat":"daily","enabled":True,"offTime":"23:00"}
        with self.assertRaisesRegex(ValueError, "plan_time_conflict"):
            self.scheduler.apply(1, snapshot(on, off, dict(off, id="later")))
        self.assertEqual(self.scheduler.state["revision"], 0)
        self.assertFalse(self.commits)
        self.at("2026-12-18T22:59")
        self.assertIsNone(self.at("2026-12-18T23:00"))

    def test_hold_survives_schedule_update_and_restart_then_explicit_resume(self):
        self.scheduler.apply(1, snapshot(PAIR))
        self.scheduler.set_manual_hold(True)
        self.scheduler.apply(2, snapshot(PAIR))
        self.scheduler=Scheduler(self.commits.append,self.commits[-1])
        self.at("2026-12-18T22:59")
        self.assertIsNone(self.at("2026-12-18T23:00"))
        self.scheduler.set_manual_hold(False,stamp("2026-12-18T23:00:05"))
        self.assertIsNone(self.at("2026-12-18T23:00:20"))
        self.at("2026-12-19T06:59")
        self.assertEqual(self.at("2026-12-19T07:00")["action"],"off")

    def test_clock_invalid_boot_jump_and_backwards_do_not_replay(self):
        self.scheduler.apply(1,snapshot(PAIR))
        self.at("2026-12-18T22:58")
        self.assertIsNone(self.at("2026-12-18T23:00"))  # skipped 22:59
        self.assertIsNone(self.at("2026-12-18T22:59",discontinuity=True))
        self.assertIsNone(self.at("2026-12-18T23:00"))  # not a second opportunity
        self.assertIsNone(self.at("2026-12-19T06:59",clock_valid=False))
        self.assertIsNone(self.at("2026-12-19T07:00"))  # skip clock recovery minute

    def test_update_cannot_trigger_current_minute_and_revision_is_idempotent(self):
        when=stamp("2026-12-18T23:00")
        self.at("2026-12-18T22:59")
        self.assertTrue(self.scheduler.apply(1,snapshot(PAIR),when))
        self.assertFalse(self.scheduler.apply(1,snapshot(PAIR),when))
        with self.assertRaises(ValueError):self.scheduler.apply(1,snapshot())
        self.assertIsNone(self.at("2026-12-18T23:00"))

    def test_storage_failure_before_returning_action(self):
        self.scheduler.apply(1,snapshot(PAIR))
        self.at("2026-12-18T22:59")
        def broken(_):raise OSError("temporary NVS failure")
        self.scheduler.save=broken
        with self.assertRaises(OSError):self.at("2026-12-18T23:00")
        self.scheduler.save=self.commits.append
        self.assertIsNone(self.at("2026-12-18T23:00:05"))

    def test_validation(self):
        for invalid in (
            snapshot(dict(PAIR, offTime="23:00")),
            snapshot(dict(PAIR, onTarget=dict(ON,power=False))),
            snapshot(dict(PAIR, weekdays=[True])),
            snapshot(PAIR,PAIR),
            snapshot({"id":"x","enabled":True,"repeat":"once","date":"2026-02-29","offTime":"20:00"}),
            snapshot(dict(PAIR, onTarget=dict(ON,verticalSwing=True,verticalPosition="auto"))),
        ):
            with self.assertRaises(ValueError):
                validate_plan_set(invalid)

if __name__=="__main__":
    unittest.main()
