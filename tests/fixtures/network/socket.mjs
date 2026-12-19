// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';
import {lookup} from 'node:dns';
import {lookup as resolveHost} from 'node:dns/promises';
import net from 'node:net';
import process from 'node:process';

const [host, portArg] = process.argv.slice(2);
const port = Number(portArg);
const family = host === '::1' ? 6 : 4;

function check(ok, message) {
  if (!ok) throw new Error(message);
}

// Cancel submitted work before the resolver can hand results back to JS.
// A separate live request must still complete, with no late second callback.
const controller = new AbortController();
const {signal} = controller;
let callbacks = 0, cancellations = 0, synchronous = true;
const cancelled = new Promise(resolve => {
  lookup('localhost', {signal}, error => {
    cancellations++;
    check(!synchronous, 'Synchronous cancellation');
    resolve(error);
  });
});
const pending = resolveHost('localhost', {signal}).then(() => null, error => error);
const live = new Promise((resolve, reject) => {
  lookup(host, {family}, (error, address, version) => {
    callbacks++;
    if (error) return reject(error);
    check(!synchronous && address === host && version === family, 'Wrong callback lookup');
    resolve();
  });
});
controller.abort();
synchronous = false;
for (const error of await Promise.all([cancelled, pending])) {
  check(error?.name === 'AbortError' && error.code === 'ABORT_ERR', 'Missing DNS abort');
}
await live;
const rows = await resolveHost(host, {family, all:true});
check(rows.length === 1 && rows[0].address === host && rows[0].family === family,
      'Wrong promise lookup');

// Let connect submit its DNS request, then abort before the next I/O turn.
// The listener accepts only the subsequent live socket.
const stop = new AbortController();
const abortedEvents = [];
const opening = net.connect({host:'localhost', family, port, signal:stop.signal});
const closed = new Promise(resolve => {
  opening.on('connect', () => abortedEvents.push('connect'));
  opening.on('error', error => abortedEvents.push(error.code));
  opening.on('close', hadError => {
    abortedEvents.push('close:' + hadError);
    resolve();
  });
});
await Promise.resolve();
check(opening.connecting, 'Socket did not start connecting');
stop.abort();
await closed;
check(opening.destroyed && !opening.connecting, 'Aborted socket still open');

const prefix = Buffer.from('queued:');
const storage = new Uint8Array(128 * 1024 + 11);
const payload = storage.subarray(7, storage.length - 4);
for (let i = 0; i < payload.length; i++) payload[i] = i & 255;
const suffix = ':after-drain';
const expected = Buffer.concat([prefix, Buffer.from(payload), Buffer.from(suffix)]);
let received = 0;
await new Promise((resolve, reject) => {
  const socket = net.createConnection({host, port, family, timeout:8000});
  let connected = false, drained = false, paused = false, resumed = false, ended = false;
  socket.on('error', reject);
  socket.on('connect', () => {
    check(!connected && !socket.connecting, 'Wrong connect state');
    check(socket.remoteAddress === host && socket.remotePort === port, 'Wrong TCP peer');
    connected = true;
    check(socket.write(payload) === false, 'Missing backpressure');
    storage.fill(0x55); // queued native bytes must not alias a JS subarray
  });
  socket.on('drain', () => {
    check(connected && !drained, 'Unexpected drain');
    drained = true;
    socket.end(suffix);
  });
  socket.on('data', chunk => {
    check(drained && !paused && !ended && chunk.length > 0, 'Unexpected data');
    for (const byte of chunk) {
      if (byte !== expected[received]) throw new Error('Wrong echo byte at ' + received);
      received++;
    }
    if (!resumed) {
      paused = true;
      socket.pause();
      setTimeout(() => {
        paused = false;
        resumed = true;
        socket.resume();
      }, 25);
    }
  });
  socket.on('end', () => {
    check(resumed && !ended && received === expected.length, 'Premature or duplicate EOF');
    ended = true;
  });
  socket.on('close', hadError => {
    check(!hadError && ended && socket.destroyed, 'Unexpected TCP close');
    resolve();
  });
  check(socket.connecting && socket.write(prefix.buffer) === true, 'Failed preconnect write');
  prefix.fill(0x66);
});
check(callbacks === 1 && cancellations === 1, 'DNS callback count');
check(abortedEvents.join(',') === 'ABORT_ERR,close:true', 'Socket abort events: ' + abortedEvents);
console.log('echo', host, received);
