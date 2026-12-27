// SPDX-License-Identifier: MIT
// Run with Node. Make delayed responses deterministic without a live server.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import {setImmediate as flush} from 'node:timers/promises';

const script = readFileSync(new URL('../../../examples/large-assets/viewer.js', import.meta.url), 'utf8');
const metadata = {ok: true, json: async () => ({pages: 2, size: 8, pageBytes: 4})};
const page = {ok: true, arrayBuffer: async () => new ArrayBuffer(4)};

for (const state of ['info', 'response', 'body', 'error', 'retry']) {
  const nodes = {
    canvas: {getContext: () => ({
      createImageData: () => ({data: new Uint8Array(16)}), putImageData() {}
    })},
    '#stride': {value: '4'}, '#quit': {}, main: {}, '#status': {}
  };
  const pending = Promise.withResolvers();
  let stopped = false;
  let closes = 0;
  const document = {querySelector(id) {
    assert(!stopped || id === 'main', 'Late access to ' + id);
    return nodes[id] ??= {};
  }};
  async function fetch(path) {
    if (path === 'info') return state === 'info' ? pending.promise : metadata;
    if (path === 'page/0') return page;
    if (path === 'page/1')
      return state === 'body' ? {ok: true, arrayBuffer: () => pending.promise} : pending.promise;
    assert.equal(path, 'close');
    closes++;
    return {ok: state !== 'retry' || closes > 1};
  }
  runInNewContext(script, {document, fetch, setInterval() {}, clearInterval() { stopped = true; }});
  await flush();
  const request = state === 'info' ? undefined : nodes['#next'].onclick();
  await flush();
  const quit = nodes['#quit'];
  await Promise.all([quit.onclick(), quit.onclick()]);
  assert.equal(closes, 1);
  const status = nodes['#status'].textContent;
  if (state === 'error') pending.reject(new Error('Disconnected'));
  else pending.resolve(state === 'info' ? metadata : state === 'body' ? new ArrayBuffer(4) : page);
  await request;
  await flush();
  assert.equal(nodes['#status'].textContent, status);
  if (state === 'retry') {
    assert.equal(quit.disabled, false);
    assert.equal(nodes['#number'].textContent, 'Page 1 of 2');
    await quit.onclick();
  }
  assert(stopped && quit.disabled);
  assert.match(nodes.main.textContent, /^Closed/);
  console.log('verified', state);
}
