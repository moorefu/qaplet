# SPDX-License-Identifier: MIT
"""Join the last cumulative CLI sample with the existing M4.1 latency rows."""
import argparse
import csv
import json
from pathlib import Path


def report(root):
    meta = json.loads((root/'meta.json').read_bytes())
    rows = json.loads((root/'summary.json').read_bytes())
    for line in (root/'raw.jsonl').read_text(encoding='utf-8').splitlines():
        raw = json.loads(line)
        if raw['runtime'] != 'qaplet':
            continue
        samples = [json.loads(s[4:]) for s in raw['stderr'].splitlines() if s.startswith('M42 ')]
        selected = [r for r in rows if r['runtime'] == 'qaplet' and
                    (r['layer'], r['size']) == (raw['layer'], raw['size'])]
        if raw['exit'] or not samples or not selected or any(
                r['problems'] or r['failed'] or not r['ok'] for r in selected):
            raise ValueError(f"Missing or failed measurement in {root}")
        # GC may run during teardown. Snapshots are cumulative, not additive.
        yield dict(run=root.name, sha256=meta['qaplet_sha256'], layer=raw['layer'],
                   size=raw['size'], measured=sum(r['ok'] for r in selected),
                   lag_p95_ms_by_count=json.dumps({r['count']: r['lag_ms']['p95'] for r in selected}),
                   **samples[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('directories', nargs='+', type=Path)
    args = parser.parse_args()
    rows = [row for folder in args.directories for row in report(folder)]
    if not rows:
        parser.error('no profile rows')
    with args.output.open('x', newline='', encoding='utf-8') as output:
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
