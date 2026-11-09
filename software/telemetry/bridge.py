#!/usr/bin/env python3
"""
AFD telemetry bridge: polls the feeder's /api/status and writes it to InfluxDB.

Runs on any machine that can reach the feeder (laptop, Raspberry Pi). The ESP32
is not involved beyond answering the same JSON API the dashboard already uses.

    python bridge.py                                     # sim on localhost -> InfluxDB on localhost
    python bridge.py --feeder http://192.168.1.42 --user admin --password fish    # a real board
    INFLUX_TOKEN=... python bridge.py --influx http://nas.local:8086

Standard library only. Every poll writes one `feeder` point; when lastDispense
changes, one extra `dispense` point timestamped at the dispense. One log line per
write; a failed poll or write is printed and retried on the next interval.
See README.md for the Docker stack this feeds.
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

DEFAULT_TOKEN = "afd-dev-token"     # matches docker-compose.yml; development only
FLOAT_FIELDS = ("hopperGrams", "levelPct", "battery")


# ------------------------------------------------------------ line protocol --
def _escape_tag(value):
    """Tag keys/values: escape commas, spaces and equals signs."""
    return str(value).replace(",", "\\,").replace(" ", "\\ ").replace("=", "\\=")


def _escape_string(value):
    """String field values: escape backslashes and double quotes, in that order."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def format_lines(status, source, ts, dispense_ts=None):
    """InfluxDB line-protocol lines for one /api/status payload.

    status:      the JSON dict from /api/status
    source:      tag value, e.g. "sim" or "esp32"
    ts:          Unix seconds for the feeder point
    dispense_ts: Unix seconds of a dispense that just completed, or None for no dispense point
    """
    tag = _escape_tag(source)
    fields = []
    for key in FLOAT_FIELDS:
        v = status.get(key)
        if _is_number(v):
            fields.append(f"{key}={float(v)!r}")
    fields.append(f"batteryLow={1 if status.get('batteryLow') else 0}i")
    fields.append(f"dispensing={1 if status.get('dispensing') else 0}i")
    fields.append(f'phase="{_escape_string(status.get("phase") or "")}"')
    fields.append(f'lastError="{_escape_string(status.get("lastError") or "")}"')
    lines = [f"feeder,source={tag} {','.join(fields)} {int(ts)}"]
    if dispense_ts is not None:
        portion = status.get("portionGrams")
        portion = float(portion) if _is_number(portion) else 0.0
        lines.append(f"dispense,source={tag} portionGrams={portion!r} {int(dispense_ts)}")
    return lines


def dispense_timestamp(iso, now):
    """Unix seconds for a lastDispense value. Falls back to `now` when the value is
    unparseable, in the future, or more than an hour old: the simulator's clock can
    run hundreds of times faster than real time, and a point in the future or far in
    the past would not show on a live dashboard."""
    try:
        ts = datetime.fromisoformat(str(iso)).timestamp()
    except (TypeError, ValueError):
        return int(now)
    return int(ts) if now - 3600 < ts <= now + 5 else int(now)


# -------------------------------------------------------------------- I/O --
def fetch_status(feeder, user=None, password=None, timeout=5):
    req = urllib.request.Request(feeder.rstrip("/") + "/api/status")
    if password is not None:
        cred = base64.b64encode(f"{user or ''}:{password}".encode()).decode()
        req.add_header("Authorization", "Basic " + cred)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def write_lines(influx, token, org, bucket, lines, timeout=5):
    query = urllib.parse.urlencode({"org": org, "bucket": bucket, "precision": "s"})
    req = urllib.request.Request(
        f"{influx.rstrip('/')}/api/v2/write?{query}",
        data=("\n".join(lines) + "\n").encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Token {token}", "Content-Type": "text/plain; charset=utf-8"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


def _log(msg, err=False):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr if err else sys.stdout, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--feeder", default="http://localhost:8080", help="feeder base URL (sim or ESP32)")
    ap.add_argument("--influx", default="http://localhost:8086", help="InfluxDB base URL")
    ap.add_argument("--token", default=os.environ.get("INFLUX_TOKEN", DEFAULT_TOKEN),
                    help="InfluxDB API token (default from INFLUX_TOKEN, else the dev token)")
    ap.add_argument("--org", default="afd")
    ap.add_argument("--bucket", default="feeder")
    ap.add_argument("--interval", type=float, default=10.0, help="seconds between polls")
    ap.add_argument("--user", default=None, help="feeder Basic Auth user (any name works for the feeder)")
    ap.add_argument("--password", default=None, help="feeder Basic Auth password")
    args = ap.parse_args()

    _log(f"bridge: {args.feeder}/api/status -> {args.influx} (org {args.org}, bucket {args.bucket}) "
         f"every {args.interval:g} s. Ctrl-C to stop.")
    last_dispense = None
    first_poll = True
    try:
        while True:
            now = int(time.time())
            try:
                status = fetch_status(args.feeder, args.user, args.password)
                source = "sim" if status.get("sim") else "esp32"
                seen = status.get("lastDispense")
                # a dispense point only when lastDispense moves; the first poll just learns the current value
                dispense_ts = dispense_timestamp(seen, now) if (seen and seen != last_dispense and not first_poll) else None
                last_dispense, first_poll = seen, False
                lines = format_lines(status, source, now, dispense_ts)
                write_lines(args.influx, args.token, args.org, args.bucket, lines)
                _log(f"wrote {len(lines)} point(s) from {source}: {status.get('hopperGrams')} g, "
                     f"{status.get('battery')} V" + (", dispense" if dispense_ts else ""))
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")[:200]
                _log(f"HTTP {e.code} from {e.url}: {body}", err=True)
            except Exception as e:  # one bad poll must not stop the bridge
                _log(f"{type(e).__name__}: {e}", err=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        _log("stopped")


if __name__ == "__main__":
    main()
