"""Reproduce the M4 startup measurement with controlled copy placement."""
import csv, hashlib, os, pathlib, shutil, statistics, subprocess, sys, tempfile, time
P = pathlib.Path
out = P(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
def measure(src, scratch):
    target = scratch / 'qaplet.com'
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    shutil.copyfile(src, target)
    target.chmod(0o755)
    assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
    with tempfile.TemporaryDirectory(dir='/tmp') as temp:
        for fs, exe in [('mounted',src),('ext4',target)]:
            for cache in ['fresh','reuse']:
                for wrapper in [False,True]:
                    for rep in range(4):
                        home = P(temp) / (str(rep)+fs+str(wrapper) if cache=='fresh' else 'shared')
                        home.mkdir(exist_ok=True)
                        args = (['/usr/bin/time','-f','%M','-o',str(scratch/'rss')] if wrapper else [])+['/bin/bash',exe,'--version']
                        start = time.perf_counter()
                        result = subprocess.run(args,env=dict(os.environ,HOME=str(home),TMPDIR=str(home)),cwd=home,capture_output=True,check=True)
                        elapsed = round((time.perf_counter()-start)*1000,3)
                        assert b'ABI 1' in result.stdout
                        yield digest,fs,cache,wrapper,rep,elapsed,sum(p.is_file() for p in home.rglob('*'))
with tempfile.TemporaryDirectory(dir='/var/tmp') as tmp, (out/'startup.csv').open('w',newline='') as dest:
    write=csv.writer(dest)
    write.writerow(['sha256','fs','cache','time_wrapper','sample_0_warmup','wall_ms','cache_files'])
    for x in sys.argv[2:]:
        grouped={}
        for row in measure(P(x).resolve(),P(tmp)):
            write.writerow(row)
            dest.flush()
            if row[4]: grouped.setdefault(row[1:4],[]).append(row[5])
        print(x,[(key,statistics.median(values)) for key,values in grouped.items()])
