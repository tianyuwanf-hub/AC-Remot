#!/usr/bin/env python3
"""R6 controller poller simulator. Never controls GPIO, Wi-Fi or an AC."""
import argparse
import http.client
import json
import os
import time
from relay import DEVICE_ID, TOKEN


def call(port, path, token, value):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
    try:
        conn.request("POST", path, json.dumps(value, separators=(",", ":")),
                     {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = conn.getresponse()
        return response.status, json.loads(response.read(32_768))
    finally:
        conn.close()


def run_once(port, device, token, pretend_emit=False):
    base = f"/v1/devices/{device}"
    start = time.monotonic()
    status, response = call(port, base + "/poll", token, {})
    if status != 200:
        raise RuntimeError(f"Poll rejected: HTTP {status}")
    command = response["command"]
    if command is None:
        return None
    remaining = command["remainingMs"] - (time.monotonic() - start) * 1000
    ack = {"id": command["id"], "attemptToken": command["attemptToken"], "status": "failed"}
    if remaining <= 0:
        ack["errorCode"] = "local_expired"
    elif pretend_emit:
        # Explicit opt-in simulation only; no GPIO or actual IR sender exists here.
        ack["status"] = "emitted"
    else:
        ack["errorCode"] = "ir_profile_unconfigured"
    status, response = call(port, base + "/ack", token, ack)
    if status != 200:
        raise RuntimeError(f"Ack rejected: HTTP {status}; the command will not be sent again")
    return response


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8652)
    parser.add_argument("--device", default="R6-demo")
    parser.add_argument("--pretend-emit", action="store_true",
                        help="Fake an emitter ACK explicitly; never sends real IR")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("R6_DEVICE_TOKEN", "")
    if not DEVICE_ID.fullmatch(args.device) or not TOKEN.fullmatch(token):
        parser.error("Use a valid --device and set R6_DEVICE_TOKEN")
    try:
        while True:
            result = run_once(args.port, args.device, token, args.pretend_emit)
            if result is not None or not args.watch:
                print(json.dumps({"simulationOnly": True, "result": result}, ensure_ascii=False), flush=True)
            if not args.watch:
                return
            time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
