#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Explicit acquisition of the exact upstream lexical path source and license."""
import argparse, hashlib, json, urllib.request
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
    files=[]
    for name in ('lib/path.js','LICENSE'):
        url='https://raw.githubusercontent.com/nodejs/node/v24.21.0/'+name
        with urllib.request.urlopen(url,timeout=60) as response:data=response.read(262144)
        dest=a.output_dir/Path(name).name;dest.write_bytes(data)
        files.append({'url':url,'path':str(dest.resolve()),'sha256':hashlib.sha256(data).hexdigest(),'size_bytes':len(data)})
    (a.output_dir/'receipt.json').write_text(json.dumps({'version':'v24.21.0','files':files},indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
