// SPDX-License-Identifier: MIT
// Serve two fixed, local fixtures. Never use a request path as a filename.
import http from 'node:http';
import {readFileSync} from 'node:fs';
const metadata = readFileSync('package.json.fixture');
const tarball = readFileSync('package.tgz');
const origin = http.createServer((req,res) => {
  if (req.url === '/package') {
    res.setHeader('content-type','application/json');
    res.end(metadata);
  } else if (req.url === '/archive') {
    res.setHeader('content-type','application/octet-stream');
    res.end(tarball);
  } else {
    res.statusCode = 404;
    res.end('not found');
  }
});
await new Promise((ok,fail) => {
  origin.on('error',fail);
  origin.listen(0,'127.0.0.1',ok);
});
try {
  const url = 'http://127.0.0.1:' + origin.address().port;
  const info = await (await fetch(url+'/package')).json();
  if (!info.dist?.integrity) throw Error('missing integrity');
  const data = new Uint8Array(await (await fetch(url+'/archive')).arrayBuffer());
  if (data.length !== tarball.length || !data.every((b,i)=>b===tarball[i])) throw Error('static transfer');
  const missing = await fetch(url+'/missing');
  if (missing.status !== 404 || await missing.text() !== 'not found') throw Error('missing response');
  console.log(JSON.stringify([info.name, info.version, info.dist.integrity, data.length]));
} finally {
  await new Promise(ok=>origin.close(ok));
}
