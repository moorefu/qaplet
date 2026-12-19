# SPDX-License-Identifier: MIT
"""Exercise the local API and static file example against cached npm bytes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('tool', type=Path)
parser.add_argument('cache', type=Path)
args = parser.parse_args()
base = args.cache/'npm-m3-02'
with tempfile.TemporaryDirectory() as directory:
    cwd = Path(directory)
    shutil.copyfile(Path(__file__).with_suffix('.mjs'), cwd/'api.mjs')
    name = 'commander-15.0.0'
    tgz = (base/(name+'.tgz')).read_bytes()
    identity = 'sha512-'+base64.b64encode(hashlib.sha512(tgz).digest()).decode()
    expected = ['commander','15.0.0',identity,len(tgz)]
    (cwd/'package.json.fixture').write_bytes((base/(name+'.json')).read_bytes())
    (cwd/'package.tgz').write_bytes(tgz)
    cmd = ([] if os.name=='nt' else ['/bin/bash']) + [
        str(args.tool.resolve()),'run','--compat=node','api.mjs']
    result = subprocess.check_output(cmd,cwd=cwd,timeout=15)
    if json.loads(result) != expected:
        raise ValueError('npm metadata identity mismatch')
    print(result.decode().strip())
