"""Closed-minute reservations for already validated R6 plan snapshots.

Use ISO weekdays and calendar arithmetic only. No server-local clock, finite
forecast horizon or precedence by action/order. This module is used by both
the loopback relay and board-side Python reference.
"""
from datetime import date, timedelta
from itertools import combinations
from typing import NamedTuple, Optional


class Segment(NamedTuple):
    days: frozenset
    day: Optional[date]
    lo: int
    hi: int


def minute(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def segments(plan):
    if not plan["enabled"]:
        return ()
    day = date.fromisoformat(plan["date"]) if plan["repeat"] == "once" else None
    days = frozenset((day.isoweekday(),) if day else plan.get("weekdays", range(1, 8)))
    lo = minute(plan.get("onTime") or plan["offTime"])
    hi = minute(plan.get("offTime") or plan["onTime"])
    if lo <= hi:
        return (Segment(days, day, lo, hi),)
    tomorrow = day + timedelta(days=1) if day else None
    return (Segment(days, day, lo, 1439),
            Segment(frozenset(d % 7 + 1 for d in days), tomorrow, 0, hi))


def overlap(a, b):
    return (not a.days.isdisjoint(b.days)
            and not (a.day and b.day and a.day != b.day)
            and max(a.lo, b.lo) <= min(a.hi, b.hi))


def conflicting_pairs(plans):
    windows = [(p["id"], segments(p)) for p in plans if p["enabled"]]
    return [(i, j) for (i, a), (j, b) in combinations(windows, 2)
            if any(overlap(x, y) for x in a for y in b)]
