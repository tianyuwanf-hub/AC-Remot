"""Testable board-side R6 v0.4 schedule reference (no network/GPIO/IR)."""
from copy import deepcopy
from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plan_windows import conflicting_pairs

ZONE_NAME = "Asia/Shanghai"
ZONE = ZoneInfo(ZONE_NAME)
MAX_PLANS = 24
TIME_PATTERN = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d\Z", re.ASCII)
DATE_PATTERN = re.compile(r"20\d{2}-\d{2}-\d{2}\Z", re.ASCII)
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
TARGET_BOOLEAN = {"verticalSwing", "sleep", "display", "auxHeat"}
TARGET_REQUIRED = {"power", "mode", "tempC", "fan"}


def _parse_date(s):
    if type(s) is not str or not DATE_PATTERN.fullmatch(s):
        raise ValueError("invalid date")
    return date.fromisoformat(s)


def _parse_time(s):
    if type(s) is not str or not TIME_PATTERN.fullmatch(s):
        raise ValueError("invalid time")
    return time.fromisoformat(s)


def _target_is_valid(t):
    if type(t) is not dict or not TARGET_REQUIRED <= t.keys() or t.keys() - TARGET_REQUIRED - TARGET_BOOLEAN - {"verticalPosition"}:
        return False
    if (t["power"] is not True or t["mode"] not in ("heat", "auto", "fan", "dry", "cool") or
            t["fan"] not in ("auto", "low", "medium", "high") or
            type(t["tempC"]) is not int or not 16 <= t["tempC"] <= 32):
        return False
    if any(type(t[k]) is not bool for k in TARGET_BOOLEAN & t.keys()):
        return False
    return "verticalPosition" not in t or (
        t.get("verticalSwing") is not True and
        t["verticalPosition"] in ("auto", "step1", "step2", "step3", "step4", "step5")
    )


class PlanConflict(ValueError):
    """A stored set may be inspected and replaced, but must never run."""
    def __init__(self, pairs):
        self.pairs = tuple(pairs)
        super().__init__("plan_time_conflict")


def validate_plan_set(snapshot):
    """Raise ValueError for malformed snapshots, including conflicting same-plan times."""
    if (type(snapshot) is not dict or set(snapshot) != {"schemaVersion", "timeZone", "plans"} or
            type(snapshot["schemaVersion"]) is not int or snapshot["schemaVersion"] != 1 or
            snapshot["timeZone"] != ZONE_NAME or type(snapshot["plans"]) is not list or
            len(snapshot["plans"]) > MAX_PLANS):
        raise ValueError("invalid plan set")
    identifiers = set()
    for p in snapshot["plans"]:
        if type(p) is not dict or not {"id", "enabled", "repeat"} <= p.keys():
            raise ValueError("invalid plan")
        ident, repeat = p["id"], p["repeat"]
        if type(ident) is not str or not ID_PATTERN.fullmatch(ident) or ident in identifiers or type(p["enabled"]) is not bool:
            raise ValueError("invalid or duplicate plan ID")
        identifiers.add(ident)
        fields = {"id", "enabled", "repeat"}
        if repeat == "once":
            _parse_date(p.get("date"))
            fields.add("date")
        elif repeat == "weekly":
            days = p.get("weekdays")
            if type(days) is not list or not days or any(type(d) is not int or not 1 <= d <= 7 for d in days) or len(set(days)) != len(days):
                raise ValueError("invalid weekdays")
            fields.add("weekdays")
        elif repeat != "daily":
            raise ValueError("invalid repeat")
        if "onTime" in p:
            _parse_time(p["onTime"])
            if not _target_is_valid(p.get("onTarget")):
                raise ValueError("on requires a valid saved onTarget")
            fields.update({"onTime", "onTarget"})
        if "offTime" in p:
            _parse_time(p["offTime"])
            fields.add("offTime")
        if not set(p) == fields or p.get("onTime") == p.get("offTime"):
            raise ValueError("missing, identical or unsupported times")


    pairs = conflicting_pairs(snapshot["plans"])
    if pairs:
        raise PlanConflict(pairs)


def _machine_slot(now):
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("provide a timezone-aware datetime")
    return int(now.timestamp() // 60)


def _anchors(p, d):
    return (p["repeat"] == "daily" or
            p["repeat"] == "weekly" and d.isoweekday() in p["weekdays"] or
            p["repeat"] == "once" and d == _parse_date(p["date"]))


def _due_actions(snapshot, now_slot):
    local_now = datetime.fromtimestamp(now_slot * 60, ZONE)
    day = local_now.date()
    hhmm = local_now.strftime("%H:%M")
    found = []
    for p in snapshot["plans"]:
        if not p["enabled"]:
            continue
        on, off = p.get("onTime"), p.get("offTime")
        if on == hhmm and _anchors(p, day):
            found.append({"planId": p["id"], "action": "on", "target": deepcopy(p["onTarget"]), "epochMinute": now_slot})
        if off == hhmm:
            anchor = day - timedelta(days=1) if on and off < on else day
            if _anchors(p, anchor):
                found.append({"planId": p["id"], "action": "off", "target": {"power": False}, "epochMinute": now_slot})
    return found


class Scheduler:
    """State is snapshotted to storage before any output intent is returned.

    Adapter must independently verify exact Philips model/IR profile and fail
    closed. It must not replay actions from this model after reboot.
    """
    def __init__(self, save, stored=None):
        self.save = save
        self.state = deepcopy(stored) if stored is not None else {
            "revision": 0, "snapshot": {"schemaVersion": 1, "timeZone": ZONE_NAME, "plans": []},
            "manualHold": False, "consumedThrough": None,
        }
        self.blocked_pairs = ()
        try:
            validate_plan_set(self.state["snapshot"])
        except PlanConflict as conflict:
            self.blocked_pairs = conflict.pairs
        self.observed_slot = None

    def _commit(self, candidate):
        # Commit to real nonvolatile storage in the port; no emit on save error.
        self.save(deepcopy(candidate))
        self.state = candidate

    @staticmethod
    def _mark(state, slot):
        if state["consumedThrough"] is None or state["consumedThrough"] < slot:
            state["consumedThrough"] = slot

    def apply(self, revision, snapshot, now=None):
        """Replace the complete revision atomically. ACK only after apply returns."""
        if type(revision) is not int or revision < 1:
            raise ValueError("invalid revision")
        validate_plan_set(snapshot)
        if revision < self.state["revision"]:
            raise ValueError("stale revision")
        if revision == self.state["revision"]:
            if snapshot != self.state["snapshot"]:
                raise ValueError("different content for existing revision")
            return False
        saved = deepcopy(self.state)
        saved.update(revision=revision,snapshot=deepcopy(snapshot))
        if now is not None:
            self._mark(saved, _machine_slot(now))
        self._commit(saved)
        self.blocked_pairs = ()
        return True

    def set_manual_hold(self, hold, now=None):
        """Call true after manual action; only explicit resume calls false."""
        if type(hold) is not bool:
            raise ValueError("expected boolean manual hold")
        saved = deepcopy(self.state)
        saved["manualHold"] = hold
        if now is not None:
            self._mark(saved, _machine_slot(now))
        self._commit(saved)

    def tick(self, now, *, clock_valid=True, discontinuity=False):
        """
        Evaluate only the present minute; skip boot, invalid time, a clock jump,
        any minute already consumed, and missed events. Caller marks RTC/NTP
        time discontinuities even if the adjustment is under a minute.
        """
        if not clock_valid:
            self.observed_slot = None
            return None
        slot = _machine_slot(now)
        prior = self.observed_slot
        self.observed_slot = slot
        consumed = self.state["consumedThrough"]
        if prior is None or discontinuity or not prior <= slot <= prior + 1:
            # Consume current minute without dispatch. On a normal minute with
            # no action we do not write flash; persist only needed fences.
            if consumed is None or slot > consumed:
                saved = deepcopy(self.state)
                self._mark(saved, slot)
                self._commit(saved)
            return None
        if prior == slot or consumed is not None and slot <= consumed:
            return None
        if self.blocked_pairs:
            return None
        due = _due_actions(self.state["snapshot"], slot)
        if not due:
            return None
        saved = deepcopy(self.state)
        self._mark(saved, slot)
        self._commit(saved)
        # Last line of defence if an adapter violates snapshot validation.
        if saved["manualHold"] or len(due) != 1:
            return None
        (intent,) = due
        return intent
