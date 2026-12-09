"""Fake 4-servo robot that sends telemetry to the API. Lets you test the service without hardware.

Examples:
    API_KEY=dev-key python simulator/simulate.py
    python simulator/simulate.py --api-key dev-key --device arm-07 --count 50 --interval 0.2
"""

import argparse
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta


def make_sample(device_id: str, step: int, start: datetime) -> dict:
    """Build one valid telemetry record. Each servo follows its own sine wave, plus noise."""
    angles = [
        round(90 + 45 * math.sin(step * 0.3 + phase) + random.uniform(-1.0, 1.0), 2)
        for phase in (0.0, 0.8, 1.6, 2.4)
    ]
    return {
        "device_id": device_id,
        "recorded_at": (start + timedelta(seconds=step)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "voltage_v": round(6.0 + random.uniform(-0.2, 0.2), 2),
        "angles_deg": angles,
    }


def post_json(endpoint: str, payload: dict, api_key: str) -> int:
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status


def main() -> int:
    parser = argparse.ArgumentParser(description="Send simulated robot telemetry to the API.")
    parser.add_argument("--url", default="http://localhost:8000", help="base URL of the service")
    parser.add_argument("--device", default="turtle-01", help="device id (letters, digits, - _)")
    parser.add_argument("--count", type=int, default=10, help="how many records to send")
    parser.add_argument("--interval", type=float, default=0.5, help="seconds between requests")
    parser.add_argument(
        "--api-key",
        default=os.getenv("API_KEY", ""),
        help="API key sent in X-API-Key (default: the API_KEY environment variable)",
    )
    args = parser.parse_args()
    if not args.api_key:
        parser.error("no API key: pass --api-key or set the API_KEY environment variable")

    endpoint = args.url.rstrip("/") + "/telemetry"
    start = datetime.now(UTC)
    failures = 0

    for step in range(args.count):
        payload = make_sample(args.device, step, start)
        try:
            status = post_json(endpoint, payload, args.api_key)
            print(f"[{step + 1}/{args.count}] {status} angles={payload['angles_deg']}")
        except urllib.error.HTTPError as error:
            failures += 1
            body = error.read().decode()
            print(f"[{step + 1}/{args.count}] HTTP {error.code}: {body}", file=sys.stderr)
        except (urllib.error.URLError, OSError) as error:
            print(f"Cannot reach {endpoint}: {error}", file=sys.stderr)
            return 1
        time.sleep(args.interval)

    print(f"done: sent {args.count - failures}, rejected {failures}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
