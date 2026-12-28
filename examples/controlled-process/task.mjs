// SPDX-License-Identifier: MIT
import { spawn } from 'node:child_process';
import process from 'node:process';
import { EventEmitter } from 'node:events';

// Bytes, not decoded lines. A retained tail can start inside a UTF-8 sequence.
function tailBuffer(capacity) {
  const ring = new Uint8Array(capacity);
  let offset = 0, bytes = 0;
  return {
    append(chunk) {
      bytes += chunk.length;
      if (!capacity) return;
      if (chunk.length >= capacity) {
        ring.set(chunk.subarray(chunk.length - capacity));
        offset = 0;
        return;
      }
      const first = Math.min(chunk.length, capacity - offset);
      ring.set(chunk.subarray(0, first), offset);
      if (first < chunk.length) ring.set(chunk.subarray(first));
      offset = (offset + chunk.length) % capacity;
    },
    snapshot() {
      const tail = new Uint8Array(Math.min(bytes, capacity));
      if (bytes < capacity) tail.set(ring.subarray(0, bytes));
      else {
        tail.set(ring.subarray(offset));
        tail.set(ring.subarray(0, offset), capacity - offset);
      }
      return { bytes, tail, dropped: bytes - tail.length };
    }
  };
}

function bounded(value, name, max) {
  if (!Number.isInteger(value) || value < 0 || value > max)
    throw new RangeError('Invalid ' + name);
}

export function startTask(file, args = [], {
  cwd, env, signal, timeout = 0, graceMs = 1000, stopLine, tailBytes = 16384, onOutput
} = {}) {
  if (spawn.qapletProcessGroup !== true || typeof spawn.qapletGroupGrace !== 'function')
    throw new Error('Requires Qaplet process group grace support');
  if (!Array.isArray(args)) throw new TypeError('Expected an argument array');
  bounded(timeout, 'timeout', 2147483647);
  bounded(graceMs, 'graceMs', 2147483647);
  bounded(tailBytes, 'tailBytes', 1048576);
  if (stopLine !== undefined && (typeof stopLine !== 'string' || stopLine.length > 1024 || /[\r\n]/.test(stopLine)))
    throw new TypeError('Expected one short stop line');
  if (onOutput !== undefined && typeof onOutput !== 'function') throw new TypeError('Expected onOutput');
  if (signal !== undefined && !(signal instanceof AbortSignal)) throw new TypeError('Expected AbortSignal');
  signal?.throwIfAborted();

  const tails = { stdout: tailBuffer(tailBytes), stderr: tailBuffer(tailBytes) };
  const subscriptions = [];
  let child, resolve;
  const done = new Promise(callback => { resolve = callback; });
  let timer, escalation, closed = false, finished = false, pending = 0;
  let reason, error, forced = false;
  const abort = () => stop('aborted');

  function listen(target, event, callback) {
    // Readable.on may publish a data listener before starting the stream.
    subscriptions.push([target, event, callback]);
    target.on(event, callback);
  }

  function dispose() {
    clearTimeout(timer);
    clearTimeout(escalation);
    try { signal?.removeEventListener('abort', abort); } catch { /* Continue rollback. */ }
    while (subscriptions.length) {
      const [target, event, callback] = subscriptions.pop();
      try { target.removeListener(event, callback); } catch { /* Continue rollback. */ }
    }
  }

  function settle() {
    if (finished || !closed || (!reason && pending)) return;
    finished = true;
    dispose();
    resolve({ pid: child.pid, code: child.exitCode, signal: child.signalCode, signalNumber: child.qapletSignalNumber,
      reason: reason ?? 'exit', forced, groupCleanup: child.qapletGroupCleanup, error,
      stdout: tails.stdout.snapshot(), stderr: tails.stderr.snapshot() });
  }

  function force() {
    if (finished || closed) return;
    try { forced = child.kill('SIGKILL'); }
    catch (cause) { error ??= cause; }
    // A voluntarily detached process may still hold a duplicate pipe.
    child.stdout.destroy();
    child.stderr.destroy();
  }

  function stop(why) {
    if (finished || reason) return false;
    reason = why;
    clearTimeout(timer);
    // Drain even if an output sink stopped settling its promises.
    child.stdout.resume();
    child.stderr.resume();
    if (!closed && child.pid !== undefined) {
      if (!graceMs) force();
      else {
        try {
          escalation = setTimeout(force, graceMs);
          if (!spawn.qapletGroupGrace(child, graceMs)) return true;
          if (stopLine !== undefined) child.stdin.end(stopLine + '\n');
          else if (process.platform === 'win32') child.stdin.end();
          else child.kill('SIGTERM');
        } catch (cause) {
          error ??= cause;
          clearTimeout(escalation);
          force();
        }
      }
    }
    settle();
    return true;
  }

  function fail(cause) {
    if (finished) return;
    error ??= cause;
    stop('error');
  }

  try {
    // A missing executable emits a deferred error. Reserve its first
    // handler slot across argument conversion and native admission.
    const reservation = new EventEmitter();
    reservation.on('error', fail);
    try { child = spawn(file, args, { cwd, env, stdio: 'pipe', qapletProcessGroup: true }); }
    finally { reservation.removeListener('error', fail); }
    listen(child, 'error', fail);
    listen(child.stdin, 'error', fail);
    listen(child, 'close', () => { closed = true; settle(); });
    for (const name of ['stdout', 'stderr']) {
      const stream = child[name];
      listen(stream, 'error', fail);
      listen(stream, 'data', async chunk => {
        tails[name].append(chunk);
        if (!onOutput || reason) return;
        stream.pause();
        ++pending;
        try { await onOutput(name, chunk); }
        catch (cause) { fail(cause); }
        finally {
          --pending;
          if (!closed && !reason) stream.resume();
          settle();
        }
      });
    }
    signal?.addEventListener('abort', abort, { once: true });
    if (signal?.aborted) abort();
    else if (timeout) timer = setTimeout(() => stop('timeout'), timeout);
    return { pid: child.pid, cancel: () => stop('cancelled'), done };
  } catch (cause) {
    finished = true;
    dispose();
    if (child) {
      if (child.pid !== undefined) {
        try { child.kill('SIGKILL'); } catch { /* Preserve the admission error. */ }
      } else {
        // Consume only the already scheduled startup failure.
        try { child.once('error', () => {}); } catch { /* Still close the pipes. */ }
      }
      for (const pipe of child.stdio) {
        try { pipe?.destroy(); } catch { /* Still close the remaining pipes. */ }
      }
    }
    throw cause;
  }
}
