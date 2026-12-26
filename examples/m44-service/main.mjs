// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import process from 'node:process';
import {URL} from 'node:url';
import {Hono} from 'hono';
import {createLocalServer, streamResponse} from './adapter.mjs';

const page = readFileSync(new URL('./index.html', import.meta.url), 'utf8');
const app = new Hono();

app.use('*', async (c, next) => {
  await next();
  c.res.headers.set('x-service', 'qaplet');
});
app.get('/', c => c.html(page));
app.get('/hello/:name', c => c.json({
  name: c.req.param('name'),
  lang: c.req.query('lang') ?? 'en'
}));
app.post('/echo', async c => {
  if (c.req.header('content-type')?.split(';')[0] !== 'application/json')
    return c.json({error: 'expected JSON'}, 415);
  try {
    const data = await c.req.json();
    return c.json({data}, 201);
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    return c.json({error: 'invalid JSON'}, 400);
  }
});
app.notFound(c => c.json({error: 'not found'}, 404));
app.get('/error', () => { throw new Error('Example failure'); });
app.onError((error, c) => c.json({error: 'internal error'}, 500));

async function* events() {
  yield 'id: 1\ndata: ready\n\n';
  if (key) {
    // The test client initiates shutdown only after reading the first frame.
    await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        server.removeListener('draining', ready);
        reject(new Error('Timed out waiting for shutdown'));
      }, 5000);
      function ready() {
        clearTimeout(timeout);
        resolve();
      }
      server.once('draining', ready);
    });
    if (server.listening) throw new Error('Listener still active');
    console.log('draining');
  } else {
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  yield 'id: 2\ndata: done\n\n';
}
app.get('/events', () => streamResponse(events(), {
  headers: {'content-type': 'text/event-stream', 'cache-control': 'no-cache'}
}));

const server = createLocalServer(app.fetch);
const key = process.argv[2];
if (key) {
  server.on('request', (req, res) => {
    if (req.method === 'GET' && req.url === '/events')
      res.once('finish', () => console.log('events finished'));
  });
  app.post('/shutdown', c => {
    if (c.req.header('x-shutdown-key') !== key) return c.notFound();
    stop();
    server.emit('draining');
    return c.json({draining: true});
  });
}

let timer;
function stop() {
  clearTimeout(timer);
  if (server.listening) server.close(() => console.log('closed'));
}
await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
timer = setTimeout(stop, 30000);
process.stdout.write('http://127.0.0.1:' + server.address().port + '\n');
