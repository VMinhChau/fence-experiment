"""Capture count-only permission-removal events from a fixed public Wikipedia log window."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ENDPOINT = "https://en.wikipedia.org/w/api.php"
START = "2025-10-01T00:00:00Z"
STOP = "2026-01-01T00:00:00Z"
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "mediawiki_rights_trace.json"


def fetch() -> dict:
    query = {
        "action": "query", "list": "logevents", "letype": "rights", "ledir": "older",
        "leprop": "ids|timestamp|details", "lestart": STOP, "leend": START,
        "lelimit": "500", "format": "json", "maxlag": "5",
    }
    rows = []
    seen = set()
    counts = Counter()
    page = {}
    for _ in range(20):
        request = Request(f"{ENDPOINT}?{urlencode({**query, **page})}", headers={
            "User-Agent": "FENCE-Research/0.1 (public log aggregation; https://www.mediawiki.org/wiki/API:Logevents)",
        })
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(f"MediaWiki API error: {payload['error'].get('code', 'unknown')}")
        counts["pages"] += 1
        for event in payload["query"]["logevents"]:
            if not START <= event["timestamp"] < STOP:
                continue
            log_id = event["logid"]
            if log_id in seen:
                counts["duplicate_events"] += 1
                continue
            seen.add(log_id)
            counts["rights_events"] += 1
            params = event.get("params", {})
            before, after = params.get("oldgroups"), params.get("newgroups")
            if not (isinstance(before, list) and isinstance(after, list)
                    and all(isinstance(group, str) for group in (*before, *after))):
                counts["missing_memberships"] += 1
                continue
            old = set(before)
            removed = old - set(after)
            if not removed:
                counts["no_group_removed"] += 1
                continue
            rows.append({"before": len(old), "removed": len(removed)})
        page = payload.get("continue", {})
        if not page:
            break
        if "lecontinue" not in page or not set(page) <= {"continue", "lecontinue"}:
            raise RuntimeError("Unexpected permission-log continuation")
        time.sleep(0.5)
    else:
        raise RuntimeError("The permission-log window exceeded the page limit")

    if not rows:
        raise RuntimeError("The time window yielded no explicit group removals")
    rows.reverse()
    return {
        "source": "https://www.mediawiki.org/wiki/API:Logevents",
        "endpoint": ENDPOINT,
        "wiki": "English Wikipedia",
        "start_inclusive_utc": START,
        "stop_exclusive_utc": STOP,
        "order": "oldest first in the public log",
        "projection": "count-only explicit user-group removals, no usernames, reasons, log IDs, or per-event timestamps",
        "counts": {key: counts[key] for key in (
            "pages", "rights_events", "duplicate_events", "missing_memberships", "no_group_removed"
        )} | {
            "removal_events": len(rows),
            "whole_recorded_scope": sum(event["before"] == event["removed"] for event in rows),
            "partial_recorded_scope": sum(event["before"] != event["removed"] for event in rows),
            "single_group_removed": sum(event["removed"] == 1 for event in rows),
        },
        "events": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = fetch()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["counts"], indent=2))
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
