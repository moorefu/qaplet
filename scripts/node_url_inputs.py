#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline verification of the selected original and derived URL inputs."""
import base64,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SELECTED={'whatwg-url':'17.1.2','tr46':'6.0.0','punycode':'2.3.1','exodus-bytes':'1.15.1','webidl-conversions':'8.0.1'}
def sha(data):return hashlib.sha256(data).hexdigest()
def check(root=ROOT):
    base=root/'third_party/node-url';lock=json.loads((base/'source.lock.json').read_bytes())
    for name,version in SELECTED.items():
        key=name+'-'+version;item=lock['packages'][key]
        archive=(base/'originals'/(key+'.tgz')).read_bytes()
        if sha(archive)!=item['archive_sha256']:raise ValueError('URL input archive drift '+key)
        kind,encoded=item['registry_sri'].split('-',1)
        if kind!='sha512' or base64.b64encode(hashlib.sha512(archive).digest()).decode()!=encoded:raise ValueError('URL SRI mismatch '+key)
        metadata=(base/'originals'/(key+'.metadata.json')).read_bytes()
        if sha(metadata)!=item['metadata_sha256']:raise ValueError('URL metadata drift '+key)
        upstream=base/'upstream'/name
        if upstream.is_dir():
            actual={p.relative_to(upstream).as_posix() for p in upstream.rglob('*') if p.is_file()}
            if actual!=set(item['files']):raise ValueError('URL original distribution inventory drift '+key)
            for path,identity in item['files'].items():
                if sha((upstream/path).read_bytes())!=identity['sha256']:raise ValueError('URL published file drift '+key+'/'+path)
    for path,identity in lock['provenance'].items():
        if sha((base/'provenance'/path).read_bytes())!=identity['sha256']:raise ValueError('URL provenance drift '+path)
    if sha((base/'AUDITED-NOTICES.txt').read_bytes())!=lock['notices_sha256']:raise ValueError('URL notices drift')
    graph=json.loads((base/'derived-graph.json').read_bytes())
    if sha((root/'src/node_url_bundle.js').read_bytes())!=graph['bundle_sha256']:raise ValueError('URL bundle drift')
    if sha((root/'scripts/node_url_transform.cjs').read_bytes())!=graph['transformer_sha256']:raise ValueError('URL transformer drift')
    for path,digest in graph['adapter_sources'].items():
        if sha((root/path).read_bytes())!=digest:raise ValueError('URL adapter drift '+path)
    return {'original_packages':len(SELECTED),'runtime_original_packages':3,'private_modules':len(graph['modules']),'bundle_bytes':graph['bundle_bytes'],'published_generated_distribution':True}
if __name__=='__main__':print(json.dumps(check(),sort_keys=True))
