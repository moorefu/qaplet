# SPDX-License-Identifier: MIT
"""Join the last cumulative CLI sample with the existing M4.1 latency rows."""
import argparse
import csv
import json
import math
import re
from pathlib import Path


COMMON = set(('gc_calls gc_ns promise_alloc job_pops backing_attempts backing_bytes '
              'engine_malloc_bytes socket_js js_socket read_copy write_copy '
              'tls_reads tls_writes tcp_send tcp_recv buffer_alloc buffer_adopt').split())
WAITS = {'poll_calls', 'epoll_waits', 'epoll_updates', 'wsa_waits'}


def report(root):
    meta = json.loads((root/'meta.json').read_bytes())
    rows = json.loads((root/'summary.json').read_bytes())
    args = meta['args']
    if not re.fullmatch('[0-9a-fA-F]{64}', meta['qaplet_sha256'] or ''):
        raise ValueError(f"invalid tool digest in {root}")
    schema = None
    for row in rows:
        if row['runtime'] != 'qaplet':
            continue
        lag = row['lag_ms']['p95']
        if (type(lag) not in (float, int) or not math.isfinite(lag) or lag < 0 or
                any(type(v) is not int or v <= 0 for v in
                    (row['count'], row['ok'], row['batches'], args['repeats'])) or
                row['batches'] != args['repeats'] or row['ok'] != row['count'] * row['batches']):
            raise ValueError(f"invalid observation count or lag in {root}")
    expected = {(layer, size) for layer in args['layers'] for size in args['sizes']}
    groups = [(r['layer'], r['size'], r['count']) for r in rows if r['runtime'] == 'qaplet']
    if not expected or len(groups) != len(set(groups)) or set(groups) != {
            (*key, count) for key in expected for count in args['counts']}:
        raise ValueError(f"incomplete summary in {root}")
    for line in (root/'raw.jsonl').read_text(encoding='utf-8').splitlines():
        raw = json.loads(line)
        if raw['runtime'] != 'qaplet':
            continue
        key = (raw['layer'], raw['size'])
        if key not in expected:
            raise ValueError(f"duplicate or unexpected raw group {key}")
        expected.remove(key)
        samples = [json.loads(s[4:]) for s in raw['stderr'].splitlines() if s.startswith('M42 ')]
        selected = [r for r in rows if r['runtime'] == 'qaplet' and
                    (r['layer'], r['size']) == (raw['layer'], raw['size'])]
        if raw['exit'] or not samples or not selected or any(
                r['problems'] or r['failed'] or not r['ok'] for r in selected):
            raise ValueError(f"Missing or failed measurement in {root}")
        if schema is None:
            schema = set(samples[0])
        previous = {}
        for sample in samples:
            if (schema not in (COMMON, COMMON | WAITS) or set(sample) != schema or
                    any(type(n) is not int or n < 0 for n in sample.values())):
                raise ValueError(f"invalid sample in {root}")
            if any(sample[k] < value for k, value in previous.items()):
                raise ValueError(f"cumulative counters decreased in {root}")
            previous = sample
        # GC may run during teardown. Snapshots are cumulative, not additive.
        yield dict(run=root.name, sha256=meta['qaplet_sha256'], layer=raw['layer'],
                   size=raw['size'], measured=sum(r['ok'] for r in selected),
                   lag_p95_ms_by_count=json.dumps({r['count']: r['lag_ms']['p95'] for r in selected}),
                   **samples[-1])
    if expected:
        raise ValueError(f"missing raw groups {expected}")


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
