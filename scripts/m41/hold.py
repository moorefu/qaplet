# SPDX-License-Identifier: MIT
"""Sample an actual Network CLI process, separating OS and runtime accounting."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from m4_tls_test import credentials


async def sample(process, rows):
    if os.name == 'nt':
        script = """
        while ($null -ne ($p = Get-Process -Id PIDHERE -ErrorAction SilentlyContinue)) {
            [Console]::WriteLine(('{0},{1},{2},{3},{4}' -f
              [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds(), $p.WorkingSet64,
              $p.Threads.Count, $p.HandleCount, $p.TotalProcessorTime.Ticks))
            Start-Sleep -Milliseconds 45
        }""".replace('PIDHERE', str(process.pid))
        monitor = await asyncio.create_subprocess_exec(
            'powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script,
            stdout=asyncio.subprocess.PIPE)
        try:
            async for line in monitor.stdout:
                epoch, rss, threads, handles, ticks = map(int, line.split(b','))
                rows.append(dict(ms=epoch, rss=rss, threads=threads, handles=handles, cpu_ms=ticks/10000))
        finally:
            if monitor.returncode is None and process.returncode is None:
                monitor.kill()
            await monitor.wait()
    else:
        proc = Path('/proc')/str(process.pid)
        while process.returncode is None:
            try:
                fields = (proc/'stat').read_text().rsplit(')',1)[1].split()
                rows.append(dict(ms=time.time_ns()//1000000,
                                 rss=int(fields[21])*os.sysconf('SC_PAGE_SIZE'),
                                 threads=int(fields[17]), fds=len(list((proc/'fd').iterdir())),
                                 cpu_ms=sum(map(int,fields[11:13]))*1000/os.sysconf('SC_CLK_TCK')))
            except (FileNotFoundError, ProcessLookupError):
                break
            await asyncio.sleep(.045)


async def hold(reader, writer):
    try:
        await reader.read(1)
    except OSError:
        pass
    finally:
        writer.close()


async def run(args, root):
    ctx = None
    if args.mode == 'tls':
        credentials(root)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(root/'leaf.pem', root/'leaf.key')
        ctx.set_alpn_protocols(['http/1.1'])
    shutil.copyfile(HERE/'hold.mjs', root/'hold.mjs')
    async with await asyncio.start_server(hold, '127.0.0.1', 0, ssl=ctx) as server:
        cmd = ([] if os.name=='nt' else ['/bin/bash']) + [str(args.tool.resolve()),
            '--timeout-ms', '25000', 'run', '--compat=node', 'hold.mjs', '--',
            str(server.sockets[0].getsockname()[1]), args.mode, args.steps, str(args.rounds)]
        child = await asyncio.create_subprocess_exec(*cmd, cwd=root, stdout=asyncio.subprocess.PIPE,
                                                     stderr=asyncio.subprocess.PIPE)
        rows = []
        monitor = asyncio.create_task(sample(child, rows))
        try:
            output, error = await asyncio.wait_for(child.communicate(), timeout=100)
        finally:
            if child.returncode is None:
                child.kill()
                await child.wait()
            await monitor
    phases = [json.loads(line) for line in output.splitlines()]
    for phase in phases:
        seen = [r for r in rows if phase['start']+30 <= r['ms'] <= phase['end']-10]
        if seen:
            phase['os'] = seen[len(seen)//2]
    result = dict(command=cmd, sha256=hashlib.sha256(args.tool.read_bytes()).hexdigest(),
                  exit=child.returncode, stderr=error.decode(errors='replace'), runtime=phases, process=rows)
    args.out.write_text(json.dumps(result, indent=2))
    expected = 1+(args.rounds+1)*(1+len(args.steps.split(',')))
    if child.returncode or len(phases)!=expected or not all('os' in phase for phase in phases):
        raise RuntimeError(f'failed or incomplete observations in {args.out}: {error[:300]!r}')
    print(args.mode, len(phases), phases[-1])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tool',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('mode',choices=['tcp','tls'])
    parser.add_argument('--rounds',type=int,default=3)
    parser.add_argument('--steps',default='1,4,16,32,62,63,64')
    args = parser.parse_args()
    steps = list(map(int,args.steps.split(',')))
    if steps != sorted(set(steps)) or min(steps)<1 or max(steps)>64 or not 1<=args.rounds<=20:
        parser.error('use increasing counts 1..64 and 1..20 rounds')
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(run(args,Path(folder)))
