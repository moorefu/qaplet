# SPDX-License-Identifier: MIT
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import socket
import subprocess as sp
import sys
import threading
import time
import urllib.parse

from m7_test import snapshot

def require(value, detail):
    if not value:
        raise ValueError(detail)

def run(exe, host=None):
    exe = exe.resolve(strict=True)
    args = [str(host.resolve(strict=True)), 'run', str(exe), '--'] if host else [str(exe)]
    if os.name != 'nt':
        args.insert(0, 'bash')
    args.append('--mode=headless')
    start = time.perf_counter()
    record = dict(platform=platform.platform(), name=exe.name)
    target = exe if exe.name == 'explorer.com' else exe.with_name('assets.qap')
    with sp.Popen(args, cwd=exe.parent, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.PIPE) as child:
        timed_out = threading.Event()
        def kill():
            if child.poll() is None:
                timed_out.set()
                child.kill()
        # Add time only for the new full 64 MiB traversal. Keep the old
        # deadlines on the startup, page, disconnect and cleanup checks.
        full_scan = exe.name == 'explorer.com'
        timer = threading.Timer(50 + (90 if full_scan else 0), kill)
        timer.start()
        try:
            ticket = urllib.parse.urlsplit(child.stdout.readline().decode().strip())
            require(ticket.scheme == 'http' and ticket.hostname == '127.0.0.1', 'Bad local address')
            record.update(startup_ms=(time.perf_counter()-start)*1000, pid=child.pid,
                          before=snapshot(child, target))
            base = 'http://' + ticket.netloc
            def request(method, path, body=None, expected=200):
                session = http.client.HTTPConnection(ticket.hostname, ticket.port, timeout=10)
                try:
                    session.request(method, path, body, {'Origin': base, 'Content-Type': 'application/json'})
                    response = session.getresponse()
                    data = response.read()
                    require(response.status == expected, (response.status, data[:100]))
                    return response.getheader('Location') if expected == 303 else data
                finally:
                    session.close()

            start_path = ticket.path + '?' + ticket.query
            prefix = request('GET', start_path, expected=303)
            require(prefix.startswith('/') and prefix.endswith('/'), 'Bad ticket')
            require(b'Record browser' in request('GET', prefix), 'Missing home')
            request('GET', start_path, expected=403)
            request('POST', prefix+'search', b'{"start":-1,"filter":""}', expected=400)

            def status():
                return json.loads(request('GET', prefix+'status'))

            def page(at, query='', cancel=False, full=False):
                sent = time.perf_counter()
                row=json.loads(request('POST',prefix+'search',json.dumps(dict(start=at,filter=query))))
                if cancel:
                    for _ in range(100):
                        if row['position'] > 0 or row['state'] != 'reading':
                            break
                        time.sleep(.01)
                        row=status()
                    require(row['state']=='reading' and row['position']>0, 'No partial scan')
                    request('POST',prefix+'search',b'{"start":0,"filter":""}',expected=409)
                    resumed=status()
                    require(resumed['id']==row['id'] and resumed['filter']==query,'Missing refresh state')
                    row=json.loads(request('POST',prefix+'cancel/'+str(resumed['id']),b''))
                    require(row['state']=='cancelled' and 0 < row['position'] < row['size'], row['state'])
                else:
                    for _ in range(750 if full else 100):
                        if row['state']!='reading':
                            break
                        time.sleep(.12 if full else .01)
                        row=status()
                    require(row['state']=='ready',row.get('error'))
                require(row['usage']['cachedBytes']<=524288 and row['usage']['active']==0 and
                        row['usage']['inFlightBytes']==0, 'Budget not released')
                row['elapsed_ms']=(time.perf_counter()-sent)*1000
                return row

            first=page(0)
            require(first['size']==67108864 and first['position']==1280 and
                    first['usage']['loaded']==262144 and len(first['rows'])==10, 'Initial access')
            record['first']=first
            second=page(first['position'])
            require(json.loads(second['rows'][0])['id']==11, 'Cursor')
            record['second']=second
            filtered=page(0,'rEvIeW')
            require([json.loads(x)['id'] for x in filtered['rows']] == [4+i*11 for i in range(10)],'Filter')
            raw=request('GET',prefix+'export/'+str(filtered['id']))
            require(raw==(''.join(x+'\n' for x in filtered['rows'])).encode(),'Page export mismatch')
            record['export']=dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
            record['filtered']=filtered
            record['cancelled']=page(0,'not-in-telemetry',True)
            require(not record['cancelled']['rows'], 'Cancelled export')
            request('GET',prefix+'export/'+str(filtered['id']),expected=404)
            if full_scan:
                empty=page(0, 'not-in-telemetry', full=True)
                require(not empty['rows'] and empty['position'] == first['size'], 'Incomplete no-match scan')
                record['empty']=empty
            last=page(first['size']-128)
            require(len(last['rows'])==1 and json.loads(last['rows'][0])['id']==524288,'Tail row')
            record['last']=last
            record['after']=snapshot(child, target)
            stop=time.perf_counter()
            request('POST',prefix+'close',b'')
            record['exit']=child.wait(timeout=12)
            record['close_ms']=(time.perf_counter()-stop)*1000
            record['stderr']=child.stderr.read().decode(errors='replace')
            require(record['exit']==0 and not record['stderr'],record['stderr'])
            with socket.socket() as client:
                client.settimeout(2)
                require(client.connect_ex(('127.0.0.1',ticket.port))!=0,'Listening after exit')
            record['released']=True
        except BaseException:
            if child.poll() is None:
                child.kill()
            child.wait()
            print(child.stderr.read().decode(errors='replace')[:500], file=sys.stderr)
            raise
        finally:
            timer.cancel()
            timer.join()
            require(not timed_out.is_set(),'Timeout')
    return record

if __name__=='__main__':
    root=Path(sys.argv[1])
    report=Path(sys.argv[2])
    tool=Path(sys.argv[3])
    with report.open('x',encoding='utf-8') as results:
        for name in ['explorer.com','explorer.qjb','external.com']:
            entry=run(root/name,tool if name.endswith('.qjb') else None)
            print(json.dumps(entry),file=results,flush=True)
            print(name,entry['startup_ms'],entry['after']['peak_kib'],entry['close_ms'])
