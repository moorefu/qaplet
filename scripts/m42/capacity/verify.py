# SPDX-License-Identifier: MIT
"""Cross-check two hosts' full matrix and emit tidy CSV. Run without -O."""
import argparse
from collections import Counter
import csv
import itertools
import json
from pathlib import Path
import subprocess

from matrix import COUNTS, HERE, digest, summary


def check_case(row, run):
    n = row['count']
    probe = run['kind'] == 'probe'
    status = row['status']
    assert type(n) is int
    if probe and status != 'skip':
        assert row['binary'] == ('wait-64.com' if n <= 64 else 'wait-4096.com')
    if not probe and n > 64:
        assert status == 'skip' and row['reason'] == '64 runtime cap'
    elif status == 'EMFILE':
        assert probe and 0 < row['connected'] < n+1
        assert row['stderr'].startswith(f"connected={row['connected']} errno=24 ")
        assert row['exit'] in (3, 768)
    elif status == 'skip':
        assert probe and row['reason'].startswith('EMFILE at ')
    else:
        assert status == 'pass' and row['exit'] == 0 and not row['stderr']
        assert row['connected'] == n + int(probe)
        assert row['idle_ns'] >= 180000000 and row['idle_cpu_us'] >= 0
        if probe:
            assert len(row['calls']) == len(row['flags']) == run['rounds'] + 1
            assert min(row['calls']) > 0 and min(row['flags']) > 0
        elif run['kind'] == 'candidate' or 'networkSockets' in row['usage']:
            assert type(row['usage']['networkSockets']) is int and row['usage']['networkSockets'] == n
        if not probe and n == 64:
            assert 'socket limit' in row['limit']
        assert len(row['rtt_ns']) == len(row['delay_ns']) == run['rounds'] + 1
        assert row['residual_ns'] == [a-b for a,b in zip(row['rtt_ns'], row['delay_ns'])]
        for key in ('rtt', 'residual'):
            assert summary(row[key+'_ns'][1:]) == row[key+'_us']


def main():
    if not __debug__:
        raise RuntimeError('verification requires assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('build', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('runs', nargs='+', type=Path)
    args = p.parse_args()
    revision = (args.build/'context.txt').read_text().splitlines()[3]
    assert revision == '5364e285b85371fcfcae0dedc44fe47f9661920b'
    assert len(args.runs) == 6
    sources = (args.build/'sources.sha256').read_text().splitlines()
    assert sorted(line.split()[1] for line in sources) == sorted([
        'net_socket.c', 'net_socket.h', 'tcp_transport.c', 'net_wait.h', 'net_backend.h'])
    for line in sources:
        sha, name = line.split()
        src = args.build/name
        assert digest(src) == sha and src.read_bytes() == subprocess.check_output(
            ['git', '-C', args.source, 'show', revision+':src/'+name])
    print('source matches', revision)
    identities, rows, seen = {}, [], set()
    for path in args.runs:
        run = json.loads((path/'summary.json').read_text())
        host = run['platform'].split('-')[0]
        native = {'Windows':'wsapoll', 'Linux':'epoll'}[host]
        kind = run['kind']
        assert (kind, host) not in seen
        seen.add((kind, host))
        modes = {'probe':['poll',native], 'baseline':['default'],
                 'candidate':['poll','default',native]}[kind]
        identity = (run['sha256'], run['scripts'], run['rounds'])
        assert identities.setdefault(kind, identity) == identity
        if kind == 'probe':
            assert set(run['sha256']) == {'wait-64.com', 'wait-4096.com'}
        else:
            assert len(run['sha256']) == 1
        for name, sha in run['sha256'].items():
            assert name and name == Path(name).name
            assert digest(path/name) == sha
            if kind == 'probe':
                assert digest(args.build/name) == sha
        assert set(run['scripts']) == {'matrix.py', 'tail.mjs'}
        for name, sha in run['scripts'].items():
            assert digest(HERE/name) == sha
        cases = run['cases']
        assert Counter((r['count'],r['mode']) for r in cases) == Counter(
            itertools.product(COUNTS, modes))
        print(path, Counter(r['status'] for r in cases))
        for r in cases:
            if r['status'] != 'skip':
                assert r['binary'] in run['sha256']
            check_case(r, run)
            if r['status'] == 'skip' and kind == 'probe':
                assert any(c['mode'] == r['mode'] and c['count'] < r['count']
                           and c['status'] == 'EMFILE' for c in cases)
            row = dict(host=host, kind=kind, count=r['count'], mode=r['mode'],
                       status=r['status'], connected=r.get('connected'),
                       idle_ms=r['idle_ns']/1e6 if 'idle_ns' in r else None,
                       idle_cpu_us=r.get('idle_cpu_us'), idle_calls=r.get('idle_calls'))
            for key in ('rtt', 'residual'):
                for q in ('p50', 'p95', 'maximum'):
                    row[f'{key}_{q}_us'] = r.get(key+'_us', {}).get(q)
            row['note'] = r.get('reason') or r.get('limit') or r.get('stderr','').strip()
            rows.append(row)
    assert seen == set(itertools.product(['baseline', 'candidate', 'probe'], ['Windows', 'Linux']))
    assert len({entry[2] for entry in identities.values()}) == 1
    with args.output.open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == '__main__':
    main()
