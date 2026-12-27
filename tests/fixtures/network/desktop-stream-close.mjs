// SPDX-License-Identifier: MIT
import {createDesktop} from 'qaplet:desktop';
import {get} from 'node:http';
import {createDesktopHandler} from '../../../examples/desktop-shared/http.mjs';

function check(ok, message) { if (!ok) throw Error(message); }
const events = [];
const adapter = createDesktopHandler({
  fetch: () => new Response('ok'),
  snapshot: () => ({ready: true}),
  interval: () => 60000,
  onClose(reason) { events.push(reason); throw Error('application'); }
});

let count = 0;
let session;
const control = new AbortController();

// This adapter emits UTF-8 with LF framing. These fixture events are ASCII.
// Never assume a network read ends at a frame or even a line boundary.
function decoder(accept) {
  let pending = '';
  return chunk => {
    pending += chunk;
    let end;
    while ((end = pending.indexOf('\n\n')) >= 0) {
      accept(pending.slice(0, end));
      pending = pending.slice(end + 2);
    }
  };
}

function connected(path, delivered) {
  return new Promise((resolve, reject) => {
    const req = get('http://' + session.address + path + 'events', res => {
      const feed = decoder(frame => {
        if (frame === 'data: {"ready":true}') resolve();
        if (frame === 'event: closed\ndata: {}') {
          events.push('delivered');
          delivered();
        }
      });
      res.on('data', data => {
        // Force arbitrary splits even when loopback batches both writes.
        for (const character of data.toString()) feed(character);
      });
      res.on('error', reject);
    });
    req.on('error', reject);
  });
}

async function exercise() {
  session = await createDesktop({
    mode: 'headless', signal: control.signal, onClose: adapter.onClose,
    handle(req, res) {
      const id = ++count;
      const end = res.end.bind(res);
      res.end = data => {
        events.push(id);
        if (id === 1) throw Error('subscriber');
        return end(data);
      };
      return adapter.handle(req, res);
    }
  });
  const frames = [];
  const feed = decoder(frame => frames.push(frame));
  feed('first\n');
  check(!frames.length, 'Incomplete event emitted');
  feed('\nsecond\n\nthird\n\n');
  check(frames.join() === 'first,second,third', 'Coalesced events');

  const path = await new Promise((resolve, reject) => {
    get(session.url, res => {
      res.on('error', reject);
      res.on('aborted', () => reject(Error('Launch interrupted')));
      res.on('data', () => {});
      res.on('end', () => resolve(res.headers.location));
    }).on('error', reject);
  });
  let delivered;
  const received = new Promise(resolve => { delivered = resolve; });
  await connected(path, () => {});
  await connected(path, delivered);
  const before = performance.now();
  let failure;
  try { await session.close(); } catch (error) { failure = error; }
  await received;
  const elapsed = Math.round(performance.now() - before);
  check(events.join() === '1,2,close,delivered', 'Unexpected close order ' + events.join());
  check(failure instanceof AggregateError && failure.errors.map(error => error.message).join() ===
    'subscriber,application', 'Expected both errors');
  check(elapsed >= 1900 && elapsed < 5500, 'Expected bounded drain');
  console.log(JSON.stringify({events, elapsed, errors: failure.errors.map(error => error.message)}));
}

let watchdog;
try {
  const deadline = new Promise((_, reject) => {
    watchdog = setTimeout(() => reject(Error('Timed out waiting for Desktop SSE shutdown')), 7000);
  });
  await Promise.race([exercise(), deadline]);
} finally {
  clearTimeout(watchdog);
  session?.close().catch(() => {});
  control.abort();
}
