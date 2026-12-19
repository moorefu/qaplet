// SPDX-License-Identifier: MIT
// Serve a packaged page and JSON on loopback. Default mode tests the same handlers.
import http from 'node:http';
import process from 'node:process';
import {URL} from 'node:url';
import {readFileSync} from 'node:fs';

const page = readFileSync(new URL('./index.html', import.meta.url), 'utf8');
const server = http.createServer((request, response) => {
  if (request.method !== 'GET') {
    response.statusCode = 405;
    response.end();
  } else if (request.url === '/') {
    response.setHeader('content-type', 'text/html; charset=utf-8');
    response.end(page);
  } else if (request.url === '/api/status') {
    response.setHeader('content-type', 'application/json');
    response.end(JSON.stringify({status:'online'}));
  } else {
    response.statusCode = 404;
    response.end('Not found');
  }
});

await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
const base = 'http://127.0.0.1:' + server.address().port;
try {
  if (process.argv[2] === '--serve') {
    console.log(base + '/ (30s)');
    await new Promise(resolve => setTimeout(resolve, 30000));
  } else {
    await Promise.all(Array.from({length:4}, async () => {
      const get = path => fetch(base + path, {timeout:3000});
      if (await (await get('/')).text() !== page || !page.includes('Local service'))
        throw Error('Static response');
      if ((await (await get('/api/status')).json()).status !== 'online')
        throw Error('JSON response');
      const missing = await get('/main.mjs');
      if (missing.status !== 404 || await missing.text() !== 'Not found')
        throw Error('Unexpected route');
    }));
    console.log('4 clients: static, JSON, 404');
  }
} finally {
  await new Promise(resolve => server.close(resolve));
}
