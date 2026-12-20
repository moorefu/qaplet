# SPDX-License-Identifier: MIT
"""Manual local loopback readiness matrix. An explicit failure row is never a sample."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess

COUNTS = [1,4,16,32,62,63,64,65,128,256,512,1024,2048,4096]
COLUMNS = 'backend,count,scenario,sample,ready,calls,setup_ns,total_ns,wake_ns,cpu_us,ru_maxrss'.split(',')


def percentile(values, p):
    return sorted(values)[math.ceil(p * len(values))-1]


def run(folder, exe, backend, count, repetitions, csv_writer):
    command = (['/bin/bash'] if os.name != 'nt' and exe.suffix == '.com' else []) + [
        str(exe.resolve()), str(count), str(repetitions), backend]
    result = dict(backend=backend, count=count, command=command, status='failed')
    try:
        p = subprocess.run(command, cwd=folder, capture_output=True, timeout=90)
        result.update(exit=p.returncode, stderr=p.stderr.decode(errors='replace')[:512])
        if p.returncode:
            return result
        rows = list(csv.DictReader(io.StringIO(p.stdout.decode()), fieldnames=COLUMNS))
        summary = {}
        for key in ('idle','sparse','all','wake'):
            block = [r for r in rows if r['scenario']==key]
            if [int(r['sample']) for r in block] != list(range(-1,repetitions)):
                raise ValueError('missing samples')
            field = 'wake_ns' if key=='wake' else 'total_ns'
            times = [int(b[field])/1000 for b in block[1:]]
            summary[key] = dict(zip(('p50_us','p95_us','p99_us','p999_us'),
                                    (percentile(times,q) for q in (.5,.95,.99,.999))))
        for row in rows:
            if row['backend'] != backend or int(row['count']) != count:
                raise ValueError('identity mismatch')
            csv_writer.writerow(row)
        result.update(status='pass', measured_rounds=repetitions, summary=summary)
    except (subprocess.TimeoutExpired,OSError,ValueError) as exc:
        result['error'] = str(exc)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--backend', nargs='+', choices=['poll','ae','epoll'], default=['poll','ae'])
    parser.add_argument('--counts', nargs='+', type=int, default=COUNTS)
    parser.add_argument('--repeat', type=int, default=7)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    report = dict(host=platform.platform(), binary_sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(),
                  note='Sample -1 is warmup. Small sample quantiles describe observations only.', cases=[])
    with (args.out/'samples.csv').open('w',newline='') as fp:
        writer = csv.DictWriter(fp,fieldnames=COLUMNS)
        writer.writeheader()
        for backend in args.backend:
            for count in args.counts:
                result=run(args.out,args.binary,backend,count,args.repeat,writer)
                report['cases'].append(result)
                print(backend,count,result['status'],result.get('summary',{}).get('wake',{}).get('p50_us'),flush=True)
                fp.flush()
                (args.out/'summary.json').write_text(json.dumps(report,indent=2))
    return int(any(c['status'] != 'pass' for c in report['cases']))


if __name__ == '__main__':
    raise SystemExit(main())
