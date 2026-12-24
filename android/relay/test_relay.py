import concurrent.futures
import http.client
import json
import os
import tempfile
import threading
import unittest
import uuid

from relay import Relay, server_for
from simulator import run_once


APP, DEVICE, OTHER_APP, OTHER_DEVICE = (letter * 42 for letter in "abcd")
BINDINGS = {
    "R6-demo": {"appToken": APP, "deviceToken": DEVICE},
    "R6-other": {"appToken": OTHER_APP, "deviceToken": OTHER_DEVICE},
}
TARGET = {"power": True, "mode": "cool", "tempC": 25, "fan": "medium"}
BASE = "/v1/devices/R6-demo"


class RelayTests(unittest.TestCase):
    def setUp(self):
        self.now = 1797300000
        self.start()

    def start(self, db=":memory:"):
        self.relay = Relay(db, BINDINGS, clock=lambda: self.now)
        self.server = server_for(self.relay)
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.relay.db.close()

    def tearDown(self):
        self.stop()

    def receive(self, path, token=APP, value=None, base=BASE):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        try:
            conn.request("GET" if value is None else "POST", base + path,
                         None if value is None else json.dumps(value),
                         headers=headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    @staticmethod
    def payload():
        return {"id": str(uuid.uuid4()), "target": dict(TARGET)}

    def submit(self, payload=None):
        payload = payload or self.payload()
        return self.receive("/commands", value=payload)

    def poll(self):
        return self.receive("/poll", DEVICE, {})[1]["command"]

    def ack(self, c, status="emitted", **extra):
        return self.receive("/ack", DEVICE,
                            dict(id=c["id"], attemptToken=c["attemptToken"], status=status, **extra))

    def test_observes_without_leaking_claim(self):
        self.assertEqual(self.receive("/state")[1], {"deviceId":"R6-demo", "online":False, "lastCommand":None})
        code, command = self.submit()
        self.assertEqual((code, command["status"]), (202, "queued"))
        claim = self.poll()
        self.assertEqual(claim["status"], "dispatched")
        self.assertGreater(claim["remainingMs"], 0)
        self.assertTrue(self.receive("/state")[1]["online"])
        code, result = self.ack(claim)
        self.assertEqual((code, result["status"]), (200, "emitted"))
        self.assertNotIn("attemptToken", self.receive("/state")[1]["lastCommand"])
        self.assertIsNone(self.poll())
        self.assertEqual(self.ack(claim), (200, result))

    def test_binding_and_role_separation(self):
        self.assertEqual(self.receive("/state", DEVICE)[0], 401)
        self.assertEqual(self.receive("/poll", APP, {})[0], 401)
        self.assertEqual(self.receive("/state", OTHER_APP)[0], 401)
        self.assertEqual(self.receive("/state", APP, base="/v1/devices/R6-other")[0], 401)
        self.assertEqual(self.receive("/state", APP, base="/v1/devices/R6-new")[0], 401)
        self.assertEqual(self.receive("/state", OTHER_APP, base="/v1/devices/R6-other")[0], 200)

    def test_idempotent_retries_and_pending_conflict(self):
        body = self.payload()
        self.assertEqual(self.submit(body)[0], 202)
        self.assertEqual(self.submit(body)[0], 200)
        self.assertEqual(self.submit()[1]["errorCode"], "command_pending")
        changed = dict(body, target=dict(TARGET, tempC=29))
        self.assertEqual(self.submit(changed)[1]["errorCode"], "id_payload_mismatch")
        self.ack(self.poll())
        self.assertEqual(self.submit(body)[1]["status"], "emitted")
        self.assertIsNone(self.poll())

    def test_unclaimed_expiration_never_delivers(self):
        _, c = self.submit()
        self.now += 30
        self.assertIsNone(self.poll())
        self.assertEqual(self.receive("/commands/" + c["id"])[1]["status"], "expired")

    def test_lost_poll_response_becomes_unknown_not_requeued(self):
        _, c = self.submit()
        claim = self.poll()
        self.assertIsNone(self.poll())
        self.now += 31
        self.assertIsNone(self.poll())
        self.assertEqual(self.receive("/commands/" + c["id"])[1]["status"], "unknown")
        self.assertEqual(self.ack(claim)[0], 409)

    def test_poll_is_atomic_under_concurrency(self):
        self.submit()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            claims = list(pool.map(lambda _: self.poll(), range(4)))
        self.assertEqual(sum(x is not None for x in claims), 1)

    def test_fails_closed_without_philips_profile(self):
        self.submit(dict(id=self.payload()["id"], target=dict(TARGET, display=False, auxHeat=True)))
        result = run_once(self.server.server_port, "R6-demo", DEVICE)
        self.assertEqual((result["status"], result["errorCode"]), ("failed", "ir_profile_unconfigured"))

    def test_validates_typed_intents_and_conflicts(self):
        for target in (
            dict(TARGET, verticalSwing=True, verticalPosition="step2"),
            dict(TARGET, fan=["auto"]), dict(TARGET, mode="zigzag"), dict(TARGET, tempC=True),
            dict(TARGET, display=None), dict(TARGET, horizontalSwing=True)
        ):
            with self.subTest(target=target):
                self.assertEqual(self.submit(dict(id=self.payload()["id"], target=target))[0], 422)
        self.assertEqual(self.submit(dict(id=self.payload()["id"],
            target=dict(TARGET, verticalSwing=False, verticalPosition="step3")))[0], 202)

    def test_ack_requires_correct_claim_and_failed_not_emitted(self):
        self.submit()
        c = self.poll()
        self.assertEqual(self.ack(dict(c, attemptToken="z"*42))[0], 409)
        status, result = self.ack(c, "failed", errorCode="unsupported_intent")
        self.assertEqual((status, result["status"]), (200, "failed"))
        self.assertEqual(self.ack(c)[0], 409)

    def test_dispatched_survives_restart_without_reissue(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "relay.sqlite3")
            self.stop()
            self.start(db)
            self.submit()
            c = self.poll()
            self.stop()
            self.start(db)
            self.assertIsNone(self.poll())
            self.assertEqual(self.ack(c)[1]["status"], "emitted")


if __name__ == "__main__":
    unittest.main()
