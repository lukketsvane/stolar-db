"""Common CLI for comparing a pinned export with museum object records."""

import argparse
import time
from pathlib import Path

from ..common import read_rows, write_rows
from ..inputs import read_json


def refresh(description, name, api, candidates, select, *, delay=1):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("archive", type=Path, help="Pinned museum export")
    parser.add_argument("output", type=Path, help="New snapshot or an existing one to compare")
    parser.add_argument("--cached", type=Path, help="Directory with full API responses named <id>.json")
    args = parser.parse_args()

    def request(key):
        if not key.isdecimal():
            raise ValueError("Expected a numeric object identifier")
        if args.cached:
            return read_json(args.cached / (key + ".json"))
        import requests
        for attempt in range(4):
            time.sleep(delay)
            reply = requests.get(api + key, headers={"User-Agent": "STOLAR/2 (+https://github.com/lukketsvane/stolar-db)"},
                                 timeout=(10, 40))
            if attempt == 3 or reply.status_code not in {429, 502, 503, 504}:
                reply.raise_for_status()
                return reply.json()
            pause = reply.headers.get("Retry-After", "")
            if pause and not pause.isdigit():
                reply.raise_for_status()
            time.sleep(max(2 ** (attempt + 1), int(pause) if pause else 60 if reply.status_code == 429 else 0))

    rows, omitted = select(candidates(args.archive), request)
    if args.output.exists():
        if list(read_rows(args.output)) != rows:
            raise ValueError(f"Different {name} evidence. Compare using a new output file.")
    else:
        write_rows(args.output, rows)
    print(f"{len(rows)} {name} records, {sum(r['seat_height_cm'] is not None for r in rows)} seat heights", omitted)
