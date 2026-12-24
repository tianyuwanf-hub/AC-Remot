#!/usr/bin/env python3
"""R6 v0.4 private loopback reference. No deployment or IR encoder is included."""
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from plan_schema import valid_snapshot, valid_shape, conflicting_pairs

DEVICE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,256}\Z")
PATH = re.compile(r"/v1/devices/([A-Za-z0-9_-]{1,64})/(state|commands|commands/([a-f0-9-]{36})|poll|ack|plans|plan-config|plan-ack)\Z")
BOOLEAN_OPTIONS = {"verticalSwing", "sleep", "display", "auxHeat"}
BASE = {"power", "mode", "tempC", "fan"}
ACK_ERRORS = {"ir_profile_unconfigured", "unsupported_intent", "local_expired", "ir_driver_failed", "emit_result_unknown"}
MAX_JSON = 4096
MAX_PLANS_JSON = 16384


class ApiError(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


def unique_object(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError("Duplicate key")
        result[key] = val
    return result


def command_id(value):
    try:
        parsed = uuid.UUID(value)
        if parsed.version == 4 and str(parsed) == value:
            return value
    except (ValueError, AttributeError, TypeError):
        pass
    raise ApiError(422, "invalid_command_id")


def validate_target(target):
    if type(target) is not dict or not BASE <= target.keys() or target.keys() - BASE - BOOLEAN_OPTIONS - {"verticalPosition"}:
        raise ApiError(422, "invalid_target")
    if any(type(target[k]) is not bool for k in (BOOLEAN_OPTIONS & target.keys()) | {"power"}):
        raise ApiError(422, "invalid_boolean")
    if target["mode"] not in ("heat", "auto", "fan", "dry", "cool"):
        raise ApiError(422, "invalid_mode")
    if target["fan"] not in ("auto", "low", "medium", "high"):
        raise ApiError(422, "invalid_fan")
    # Input domain only; an actual IR profile still must validate all combinations.
    if type(target["tempC"]) is not int or not 16 <= target["tempC"] <= 32:
        raise ApiError(422, "invalid_temperature")
    if "verticalPosition" in target:
        if target["verticalPosition"] not in ("auto", "step1", "step2", "step3", "step4", "step5"):
            raise ApiError(422, "invalid_vertical_position")
        if target.get("verticalSwing") is True:
            raise ApiError(422, "ambiguous_vertical_intent")
    return target


def digest(s):
    return hashlib.sha256(s.encode("ascii")).digest()


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Relay:
    def __init__(self, database, bindings, ttl=30, online_window=15, clock=time.time):
        if not 1 <= ttl <= 60 or online_window <= 0:
            raise ValueError("Invalid TTL or online window")
        if type(bindings) is not dict or not bindings:
            raise ValueError("Set device bindings")
        self.bindings = {}
        used = set()
        for device_id, pair in bindings.items():
            if not DEVICE_ID.fullmatch(device_id) or type(pair) is not dict or set(pair) != {"appToken", "deviceToken"}:
                raise ValueError("Invalid device binding")
            for key in ("appToken", "deviceToken"):
                token = pair[key]
                if type(token) is not str or not TOKEN.fullmatch(token) or token in used:
                    raise ValueError("Set distinct random tokens with at least 32 URL-safe characters")
                used.add(token)
                self.bindings[device_id, key] = digest(token)

        self.db = sqlite3.connect(database, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS commands (
            device TEXT NOT NULL, id TEXT NOT NULL, target TEXT NOT NULL,
            created REAL NOT NULL, expires REAL NOT NULL, updated REAL NOT NULL,
            status TEXT NOT NULL, claim BLOB, error TEXT,
            PRIMARY KEY(device,id)
          );
          CREATE INDEX IF NOT EXISTS command_lookup ON commands(device,status,expires);
          CREATE TABLE IF NOT EXISTS plan_config (
            device TEXT PRIMARY KEY, revision INTEGER NOT NULL, snapshot TEXT NOT NULL,
            saved REAL NOT NULL, confirmed INTEGER NOT NULL
          );
          CREATE TABLE IF NOT EXISTS seen (device TEXT PRIMARY KEY,last_poll REAL NOT NULL);
        """)
        self.ttl, self.online_window, self.clock = ttl, online_window, clock
        self.lock = threading.Lock()

    def authenticate(self, device, endpoint, authorization):
        role = "deviceToken" if endpoint in ("poll", "ack", "plan-config", "plan-ack") else "appToken"
        expected = self.bindings.get((device, role))
        parts = authorization.split(" ")
        if (len(parts) != 2 or parts[0].lower() != "bearer" or
                not TOKEN.fullmatch(parts[1]) or expected is None or
                not hmac.compare_digest(expected, digest(parts[1]))):
            raise ApiError(401, "invalid_credentials")

    def _expire(self, device, now):
        self.db.execute(
            "UPDATE commands SET status=CASE status WHEN 'queued' THEN 'expired' ELSE 'unknown' END, "
            "error=CASE status WHEN 'queued' THEN 'not_dispatched_before_expiry' ELSE 'delivery_unconfirmed' END, "
            "updated=? WHERE device=? AND expires<=? AND status IN ('queued','dispatched')",
            (now, device, now)
        )

    def _row(self, device, ident):
        return self.db.execute("SELECT * FROM commands WHERE device=? AND id=?", (device, ident)).fetchone()

    def _pending(self, device):
        return self.db.execute(
            "SELECT * FROM commands WHERE device=? AND status IN ('queued','dispatched') ORDER BY rowid LIMIT 1",
            (device,)
        ).fetchone()

    @staticmethod
    def _view(row):
        if row is None:
            return None
        d = {"id": row["id"], "status": row["status"], "target": json.loads(row["target"]),
             "createdAt": iso(row["created"]), "expiresAt": iso(row["expires"]), "updatedAt": iso(row["updated"])}
        if row["error"] is not None:
            d["errorCode"] = row["error"]
        return d

    def plans(self, device, endpoint, method, body):
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT * FROM plan_config WHERE device=?", (device,)).fetchone()
            if endpoint == "plans" and method == "PUT":
                if not valid_shape(body, validate_target):
                    raise ApiError(422, "invalid_plan_snapshot")
                if conflicting_pairs(body["plans"]):
                    raise ApiError(422, "plan_time_conflict")
                value = json.dumps(body, sort_keys=True, separators=(",", ":"))
                if row is None or value != row["snapshot"]:
                    revision = 1 if row is None else row["revision"] + 1
                    self.db.execute("INSERT INTO plan_config VALUES (?,?,?,?,?) ON CONFLICT(device) DO UPDATE SET revision=excluded.revision,snapshot=excluded.snapshot,saved=excluded.saved",
                                    (device, revision, value, self.clock(), 0))
            elif row is not None:
                # A legacy DB may contain a validly shaped but conflicting set.
                # Do not return, confirm or erase it. Accept a corrective PUT.
                try:
                    previous = json.loads(row["snapshot"], object_pairs_hook=unique_object)
                    valid = valid_snapshot(previous, validate_target)
                except (ValueError, TypeError, ApiError):
                    valid = False
                if not valid:
                    raise ApiError(409, "stored_plan_requires_repair")
            if endpoint == "plan-ack":
                if set(body) != {"revision"} or type(body["revision"]) is not int or body["revision"] < 1:
                    raise ApiError(422, "invalid_plan_ack")
                if row is None or body["revision"] != row["revision"]:
                    raise ApiError(409, "plan_revision_changed")
                self.db.execute("UPDATE plan_config SET confirmed=revision WHERE device=?", (device,))
            row = self.db.execute("SELECT * FROM plan_config WHERE device=?", (device,)).fetchone()
            answer = {"revision": row["revision"] if row else 0,
                      "confirmedRevision": row["confirmed"] if row else 0}
            if row:
                answer["savedAt"] = iso(row["saved"])
            if endpoint == "plan-config":
                answer["snapshot"] = json.loads(row["snapshot"]) if row else None
            return (202 if method == "PUT" else 200), answer

    def execute(self, device, endpoint, ident, body):
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now = self.clock()
            self._expire(device, now)
            if endpoint == "state":
                seen = self.db.execute("SELECT last_poll FROM seen WHERE device=?", (device,)).fetchone()
                last = self.db.execute("SELECT * FROM commands WHERE device=? ORDER BY rowid DESC LIMIT 1", (device,)).fetchone()
                return 200, {"deviceId": device, "online": bool(seen and 0 <= now - seen[0] <= self.online_window),
                             "lastCommand": self._view(last)}
            if ident:
                row = self._row(device, command_id(ident))
                if row is None:
                    raise ApiError(404, "command_not_found")
                return 200, self._view(row)
            if endpoint == "commands":
                if set(body) != {"id", "target"}:
                    raise ApiError(422, "invalid_command")
                key = command_id(body["id"])
                target = json.dumps(validate_target(body["target"]), sort_keys=True, separators=(",", ":"))
                old = self._row(device, key)
                if old is not None:
                    if old["target"] != target:
                        raise ApiError(409, "id_payload_mismatch")
                    return 200, self._view(old)
                if self._pending(device) is not None:
                    raise ApiError(409, "command_pending")
                self.db.execute(
                    "INSERT INTO commands (device,id,target,created,expires,updated,status) VALUES (?,?,?,?,?,?,?)",
                    (device, key, target, now, now + self.ttl, now, "queued")
                )
                return 202, self._view(self._row(device, key))
            if endpoint == "poll":
                if body:
                    raise ApiError(422, "invalid_poll")
                self.db.execute(
                    "INSERT INTO seen VALUES (?,?) ON CONFLICT(device) DO UPDATE SET last_poll=excluded.last_poll",
                    (device, now)
                )
                row = self._pending(device)
                # A potentially delivered command never returns to the queue.
                if row is None or row["status"] != "queued":
                    return 200, {"command": None}
                attempt = secrets.token_urlsafe(32)
                self.db.execute(
                    "UPDATE commands SET status='dispatched',claim=?,updated=? WHERE device=? AND id=?",
                    (digest(attempt), now, device, row["id"])
                )
                view = self._view(self._row(device, row["id"]))
                view.update(attemptToken=attempt, remainingMs=int((row["expires"] - now) * 1000))
                return 200, {"command": view}
            if endpoint == "ack":
                if not {"id", "attemptToken", "status"} <= set(body) or set(body) - {"id", "attemptToken", "status", "errorCode"}:
                    raise ApiError(422, "invalid_ack")
                key, attempt, status = command_id(body["id"]), body["attemptToken"], body["status"]
                error = body.get("errorCode")
                if type(attempt) is not str or not TOKEN.fullmatch(attempt):
                    raise ApiError(422, "invalid_attempt")
                if status == "emitted":
                    if "errorCode" in body:
                        raise ApiError(422, "invalid_ack")
                elif status in ("failed", "unknown"):
                    if type(error) is not str or error not in ACK_ERRORS:
                        raise ApiError(422, "invalid_ack")
                else:
                    raise ApiError(422, "invalid_ack")
                row = self._row(device, key)
                if row is None:
                    raise ApiError(404, "command_not_found")
                if not row["claim"] or not hmac.compare_digest(row["claim"], digest(attempt)):
                    raise ApiError(409, "attempt_mismatch")
                if row["status"] == status and row["error"] == error:
                    return 200, self._view(row)
                if row["status"] != "dispatched":
                    raise ApiError(409, "command_already_final")
                self.db.execute("UPDATE commands SET status=?,updated=?,error=? WHERE device=? AND id=?",
                                (status, now, error, device, key))
                return 200, self._view(self._row(device, key))
            raise ApiError(404, "not_found")


class Handler(BaseHTTPRequestHandler):
    server_version = "R6Relay/0.3"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def log_message(self, *_args):
        # No authorization, payloads, host names or URLs to logs.
        pass

    def parse_json(self, required=True, limit=MAX_JSON):
        content_lengths = self.headers.get_all("Content-Length", [])
        if self.headers.get("Transfer-Encoding"):
            raise ApiError(400, "unsupported_body_framing")
        if not content_lengths and not required:
            return {}
        if len(content_lengths) != 1 or not re.fullmatch(r"[0-9]{1,5}", content_lengths[0]):
            raise ApiError(400, "invalid_content_length")
        n = int(content_lengths[0])
        if not required and not n:
            return {}
        if not 0 < n <= limit:
            raise ApiError(413, "invalid_body_size")
        if self.headers.get_content_type() != "application/json":
            raise ApiError(415, "expected_json")
        try:
            raw = self.rfile.read(n)
            if len(raw) != n:
                raise ValueError("Short body")
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
            if type(data) is not dict:
                raise ValueError("Expected object")
            return data
        except (ValueError, RecursionError):
            raise ApiError(400, "invalid_json") from None
        except TimeoutError:
            raise ApiError(408, "request_timeout") from None

    def route(self):
        try:
            match = PATH.fullmatch(self.path)
            if match is None:
                raise ApiError(404, "not_found")
            device, endpoint, ident = match.groups()
            plan_routes = {"plans": ("GET", "PUT"), "plan-config": ("GET",), "plan-ack": ("POST",)}
            allowed = plan_routes.get(endpoint, ("GET",) if ident or endpoint == "state" else ("POST",))
            if self.command not in allowed:
                raise ApiError(405, "method_not_allowed")
            auth = self.headers.get_all("Authorization", [])
            self.server.relay.authenticate(device, endpoint, auth[0] if len(auth) == 1 else "")
            body = {} if self.command == "GET" else self.parse_json(required=endpoint != "poll", limit=MAX_PLANS_JSON if endpoint == "plans" else MAX_JSON)
            if endpoint in plan_routes:
                status, data = self.server.relay.plans(device, endpoint, self.command, body)
            else:
                status, data = self.server.relay.execute(device, endpoint, ident, body)
        except ApiError as e:
            status, data = e.status, {"errorCode": e.code}
        except sqlite3.Error:
            status, data = 503, {"errorCode": "store_unavailable"}
        response = json.dumps(data, separators=(",", ":")).encode("utf-8")
        try:
            self.send_response(status)
            if status == 401:
                self.send_header("WWW-Authenticate", "Bearer")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    do_GET = route
    do_POST = route
    do_PUT = route


def server_for(relay, port=0):
    # Hard-coded loopback; never bind a public interface in this reference.
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.relay = relay
    return server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8652)
    parser.add_argument("--db", default=":memory:", help="Optional SQLite file for persistence across reference restarts")
    args = parser.parse_args()
    try:
        bindings = json.loads(os.environ.get("R6_RELAY_BINDINGS", "{}"), object_pairs_hook=unique_object)
        os.umask(0o077)
        relay = Relay(args.db, bindings)
    except (ValueError, sqlite3.Error):
        parser.error("Invalid R6_RELAY_BINDINGS or SQLite path; see README.md.")
    with server_for(relay, args.port) as server:
        print(f"R6 relay reference: http://127.0.0.1:{server.server_port} (loopback only)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            relay.db.close()


if __name__ == "__main__":
    main()
