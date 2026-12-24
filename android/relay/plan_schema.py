"""Strict input schema for R6 plan snapshots."""
import re
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plan_windows import conflicting_pairs
PLAN_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]\Z")
DATE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}\Z")

def valid_shape(body, validate_target):
    if type(body) is not dict or set(body) != {"schemaVersion","timeZone","plans"}:
        return False
    if type(body["schemaVersion"]) is not int or body["schemaVersion"] != 1 or body["timeZone"] != "Asia/Shanghai":
        return False
    plans=body["plans"]
    if type(plans) is not list or len(plans)>24:
        return False
    ids=set()
    for p in plans:
        if type(p) is not dict or not {"id","enabled","repeat"}<=p.keys() or p.keys()-{"id","enabled","repeat","onTime","offTime","onTarget","date","weekdays"}:
            return False
        if type(p["id"]) is not str or not PLAN_ID.fullmatch(p["id"]) or p["id"] in ids or type(p["enabled"]) is not bool:
            return False
        ids.add(p["id"])
        on,off=p.get("onTime"),p.get("offTime")
        if not ({"onTime","offTime"} & p.keys()) or ("onTime" in p and (type(on) is not str or not TIME.fullmatch(on))) or ("offTime" in p and (type(off) is not str or not TIME.fullmatch(off))) or on==off:
            return False
        if bool(on)!=("onTarget" in p) or (on and validate_target(p["onTarget"])["power"] is not True):
            return False
        if p["repeat"]=="once":
            d=p.get("date")
            if "weekdays" in p or type(d) is not str or not DATE.fullmatch(d):
                return False
            try: date.fromisoformat(d)
            except ValueError: return False
        elif p["repeat"]=="weekly":
            w=p.get("weekdays")
            if "date" in p or type(w) is not list or not 1<=len(w)<=7 or any(type(x) is not int or not 1<=x<=7 for x in w) or len(set(w))!=len(w):
                return False
        elif p["repeat"]=="daily":
            if "date" in p or "weekdays" in p:
                return False
        else:
            return False
    return True

def valid_snapshot(body, validate_target):
    return valid_shape(body, validate_target) and not conflicting_pairs(body["plans"])
