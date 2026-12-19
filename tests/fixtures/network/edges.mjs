// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import process from 'node:process';
const [url, pem] = process.argv.slice(2);
const options = {timeout:4000};
if (pem) options.ca = readFileSync(pem, 'utf8');
for (const p of ['/chunk','/gzip','/to']) {
  const response = await fetch(url+p, options);
  if ((await response.json()).message !== 'hello, Qaplet') throw new Error(p);
  console.log('pass', p);
}
for (const [path, overrides] of [
  ['/trickle', {timeout:300}], ['/invalid', {}], ['/slow', {timeout:60}], ['/hello', {maxBodySize:2}],
  ['/hello', {signal:AbortSignal.abort()}]
]) {
  try { await (await fetch(url+path, {...options,...overrides})).text(); }
  catch (e) {
    if (['/slow','/trickle'].includes(path) && e.code !== 'ETIMEDOUT') throw e;
    console.log('rejected', path, e.message); continue; }
  throw new Error('Unexpected success ' + path);
}
