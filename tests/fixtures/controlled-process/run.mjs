// SPDX-License-Identifier: MIT
import process from 'node:process';
import { EventEmitter } from 'node:events';
import { ChildProcess, spawn, execFile } from 'node:child_process';
import { startTask } from '../../../examples/controlled-process/task.mjs';

const [action, python, worker, root] = process.argv.slice(2);
const check = (ok, what) => { if (!ok) throw new Error(action + ': ' + what); };
const delay = n => new Promise(resolve => setTimeout(resolve, n));
const control = new AbortController();
const nativeKill = process.platform === 'win32' ? null : 9;

async function quota() {
  // Hold the real Runtime listener budget, then leave too little room for
  // all the controller's subscriptions. Keep the rejected child observable.
  const observers = [], subscribe = () => {};
  let capacity = 0;
  try {
    for (let i = 0; i < 64; i++) {
      const emitter = new EventEmitter();
      observers.push(emitter);
      for (let j = 0; j < 128; j++) {
        emitter.on(String(j), subscribe);
        capacity++;
      }
    }
  } catch (e) { check(e.code === 'ERR_QAPLET_LIMIT', 'listener exhaustion'); }
  check(capacity > 32 && capacity < 8192, 'unexpected listener budget');
  const available = action === 'quota-first' ? 1 : action === 'quota-late' ? 6 : 5;
  for (let i = 0; i < available; ++i) observers[0].removeListener(String(i), subscribe);
  const original = ChildProcess.prototype.on;
  let child, failure;
  ChildProcess.prototype.on = function (...values) {
    child = this;
    return original.apply(this, values);
  };
  try {
    startTask(python, ['-I', '-B', '-c',
      'import pathlib,sys,time;time.sleep(.6);pathlib.Path(sys.argv[1]).touch()', root + '/orphan'],
      { timeout: 2000 });
  } catch (e) { failure = e.code; }
  finally {
    ChildProcess.prototype.on = original;
    for (const emitter of observers) emitter.removeAllListeners();
  }
  check(failure === 'ERR_QAPLET_LIMIT' && child?.pid > 0, 'expected post-spawn refusal');
  await delay(200);
  const detached = [child, ...child.stdio].every(stream =>
    ['close', 'error', 'data'].every(event => stream.listenerCount(event) === 0));
  const destroyed = child.stdio.every(stream => stream.destroyed);
  const retry = await startTask(python, ['-I', '-c', 'print(1)']).done;
  check(retry.code === 0, 'retry after refusal');
  return { capacity, available, failure, detached, destroyed, pid: child.pid, killed: child.killed };
}

async function graceEdges() {
  const closed = child => new Promise((resolve, reject) => {
    child.on('close', resolve);
    child.on('error', reject);
  });
  if (action === 'grace-prototype') {
    const child = spawn(python, ['-I', '-c', 'pass'], { stdio: 'ignore' });
    const done = closed(child);
    let reads = 0, result;
    const hasOwn = Object.hasOwn;
    Object.defineProperty(Object.prototype, 'groupGrace', {
      configurable: true, get() { ++reads; return () => true; }
    });
    try {
      Object.hasOwn = () => true;
      result = spawn.qapletGroupGrace(child, 1);
    } finally {
      Object.hasOwn = hasOwn;
      delete Object.prototype.groupGrace;
    }
    check(await done === 0 && result === false && reads === 0, 'inherited grace property read ' + reads);
    for (const empty of [null, {}, new ChildProcess()])
      check(spawn.qapletGroupGrace(empty, 1) === false, 'no native process');
    return { reads };
  }
  if (action === 'grace-force') {
    let attempts = 0;
    const start = performance.now();
    for (const armed of [true, false, true, false]) {
      const child = spawn(python, ['-I', '-c', 'import time;time.sleep(4)'],
        { stdio: 'ignore', qapletProcessGroup: true });
      const done = closed(child);
      if (armed) check(spawn.qapletGroupGrace(child, 5000), 'first arm');
      check(child.kill('SIGKILL'), 'accepted force');
      const rearmed = spawn.qapletGroupGrace(child, 250);
      await done;
      check(rearmed === false && child.signalCode === 'SIGKILL', 'new grace after accepted force');
      check(child.qapletSignalNumber === nativeKill, 'native signal after forced termination');
      attempts++;
    }
    const elapsed = Math.round(performance.now() - start);
    check(elapsed < 4000, 'accepted force retained a deadline');
    return { attempts, elapsed };
  }
  const child = spawn(python, ['-I', '-c', 'import sys;print(1,flush=True);sys.stdin.read(1)'],
    { qapletProcessGroup: true });
  const done = closed(child);
  await new Promise(resolve => child.stdout.once('data', resolve));
  const start = performance.now();
  check(spawn.qapletGroupGrace(child, 800), 'arm before cooperative stop');
  child.stdin.end('x');
  await delay(300);
  const accepted = child.kill('SIGKILL');
  const code = await done, elapsed = Math.round(performance.now() - start);
  check(!accepted && code === 0 && elapsed >= 760, 'late kill must leave the sweep deadline intact');
  return { accepted, code, elapsed };
}

async function serial() {
  control.abort();
  let pre, invalid;
  try { startTask(python, ['-c', 'exit(91)'], { signal: control.signal }); }
  catch (e) { pre = e === control.signal.reason; }
  try { spawn(python, ['-c', 'exit(92)'], { qapletProcessGroup: 1 }); }
  catch (e) { invalid = e.code === 'ERR_INVALID_ARG_TYPE'; }
  check(pre && invalid, 'admission');
  let rejected;
  try { startTask(python, { stdio: 'ignore' }); }
  catch (e) { rejected = e instanceof TypeError; }
  check(rejected, 'no implicit options overload');
  const captured = await new Promise((resolve, reject) => {
    execFile(python, ['-I', '-c', 'print(42)'], { qapletProcessGroup: true },
      (error, stdout) => error ? reject(error) : resolve(stdout));
  });
  check(captured.trim() === '42', 'execFile control');
  const missing = await startTask(root + '/no-such-command').done;
  check(missing.reason === 'error' && missing.error && missing.pid === undefined, 'missing');
  const failed = await startTask(python, ['-c', 'exit(6)']).done;
  check(failed.reason === 'exit' && failed.code === 6 && !failed.signal, 'nonzero');
  if (process.platform !== 'win32') {
    const signaled = await startTask(python, ['-c', 'import signal; signal.raise_signal(signal.SIGUSR1)']).done;
    check(signaled.signalNumber > 0 && signaled.code === null, 'native signal');
  }
  for (let i = 0; i < 20; ++i) {
    const task = startTask(python, ['-I', '-c', 'print("retry")'], { tailBytes: i % 2 ? 0 : 64 });
    const result = await task.done;
    check(!task.cancel() && result.code === 0 && result.stdout.bytes >= 6, 'repeated task');
    check(result.stdout.tail.length === (i % 2 ? 0 : result.stdout.bytes), 'retention cap');
  }
  return { repeats: 20, pre, invalid, missing: missing.error.code };
}

async function groupFields() {
  const keys = ['qapletGroupCleanup', 'qapletSignalNumber'];
  if (action === 'group-setters') {
    for (const key of keys) Object.defineProperty(ChildProcess.prototype, key, {
      configurable: true, set() { throw new Error('Unexpected inherited setter: ' + key); }
    });
  }
  try {
    const status = [];
    for (const force of [false, true]) {
      const child = spawn(python, ['-I', '-c', 'import sys;sys.stdin.read(1)'], { qapletProcessGroup: true });
      const events = [];
      const closed = new Promise((resolve, reject) => {
        child.on('error', reject);
        child.on('exit', () => events.push('exit'));
        child.on('close', code => { events.push('close'); resolve(code); });
      });
      if (action === 'group-locked') Object.preventExtensions(child);
      if (force) {
        check(child.kill('SIGKILL'), 'force');
      } else {
        // Give Windows time to retire job members before checking job-empty.
        check(spawn.qapletGroupGrace(child, 650), 'grace');
        child.stdin.write('x');
      }
      const code = await closed;
      check(child.stdin.destroyed && events.join(',') === 'exit,close', 'incomplete child exit');
      check(code === (force ? null : 0) && child.signalCode === (force ? 'SIGKILL' : null), 'child result');
      const sweep = process.platform === 'win32' ? (force ? 'job-terminated' : 'job-empty') : 'unix-sweep';
      check(child.qapletSignalNumber === (force ? nativeKill : null) && child.qapletGroupCleanup === sweep,
        'missing group result');
      check(!child.kill('SIGKILL'), 'signal accepted after reaping');
      status.push({ code, events, sweep, signalNumber: child.qapletSignalNumber });
    }
    return { status };
  } finally {
    if (action === 'group-setters') for (const key of keys) delete ChildProcess.prototype[key];
  }
}

async function movedChild() {
  // The test runner owns the new session. Only the direct child moves to
  // the launcher's group. An optional peer stays in the originally owned group.
  const child = spawn(python, ['-I', '-B', '-c', `
import os,pathlib,sys,time
root = pathlib.Path(sys.argv[1])
assert os.getpgrp() == os.getpid()
peer = 0
if sys.argv[2].endswith('-peer'):
    peer = os.fork()
    if not peer:
        time.sleep(4)
        os._exit(73)
os.setpgid(0, os.getpgid(os.getppid()))
assert os.getpgrp() != os.getpid()
(root / 'moved').write_text(f'{os.getpid()} {peer}', encoding='ascii')
print('ready', flush=True)
time.sleep(2)
(root / 'late').touch()
`, root, action], { qapletProcessGroup: true });
  const closed = new Promise((resolve, reject) => {
    child.on('error', reject);
    child.on('close', resolve);
  });
  const signal = action === 'moved-term-peer' ? 'SIGTERM' : 'SIGKILL';
  let delivered = false;
  child.stdout.once('data', () => {
    if (action === 'moved-runtime') process.exit(23);
    delivered = child.kill(signal);
  });
  const code = await closed;
  check(delivered && code === null && child.signalCode === signal, 'direct child survived original group');
  check(child.qapletGroupCleanup === 'unix-sweep' && !child.kill('SIGKILL'), 'sweep after move');
  return { pid: child.pid, signal };
}

async function job() {
  if (action.startsWith('group-')) return groupFields();
  if (action.startsWith('moved-')) return movedChild();
  if (action.startsWith('grace-')) return graceEdges();
  let task, live = false, ticks = 0, pending = 0, peak = 0;
  const counts = { stdout: 0, stderr: 0 };
  if (action === 'ordinary') {
    // Default spawn still owns exactly its direct child. A grandchild
    // writing its own marker after root exit must be allowed to finish.
    const ordinary = spawn(python, ['-I', '-B', worker, action, root]);
    ordinary.stdout.resume();
    ordinary.stderr.resume();
    const code = await new Promise((resolve, reject) => {
      ordinary.on('error', reject);
      ordinary.on('close', resolve);
    });
    check(code === 17 && ordinary.qapletSignalNumber === undefined, 'default direct-child ownership');
    return { code };
  }
  const cleanup = action.startsWith('cleanup');
  let requested;
  const timer = setInterval(() => ++ticks, 10);
  task = startTask(python, ['-I', '-B', worker, action, root], {
    tailBytes: 257, signal: control.signal,
    timeout: action === 'detach' ? 600 : ['timeout', 'stalled'].includes(action) ? 1600 : 10000,
    graceMs: action === 'cleanup-runtime' || action === 'root-exit' ? 12000 :
      cleanup ? 650 : action === 'grace' ? 1500 : 120,
    stopLine: cleanup || action === 'grace' ? 'stop' : undefined,
    async onOutput(name, chunk) {
      counts[name] += chunk.length;
      ++pending;
      peak = Math.max(peak, pending);
      try {
        if (!live && name === 'stdout') {
          live = true;
          if (action === 'runtime') process.exit(23);
          if (action === 'cancel' || action === 'term') control.abort();
          if (cleanup || action === 'grace') {
            requested = performance.now();
            check(task.cancel() && !task.cancel(), 'single cancellation');
            if (action === 'cleanup-runtime') setTimeout(() => process.exit(23), 450);
          }
          if (action === 'sink-failure') throw new Error('output unavailable');
          if (action === 'stalled') await new Promise(() => {});
        }
        if (action === 'flood') await delay(1);
      } finally { --pending; }
    }
  });
  const r = await task.done;
  const graceElapsed = requested === undefined ? undefined : Math.round(performance.now() - requested);
  clearInterval(timer);
  check(r.pid === task.pid && !task.cancel(), 'closed');
  if (action !== 'sink-failure') check(!r.error, String(r.error));
  if (['cancel', 'timeout', 'sink-failure', 'stalled'].includes(action)) {
    const why = { cancel: 'aborted', timeout: 'timeout', 'sink-failure': 'error', stalled: 'timeout' };
    check(live && r.reason === why[action] && r.forced && r.signal === 'SIGKILL', 'escalation');
    check(r.signalNumber === nativeKill && r.code === null, 'native signal after escalation');
    if (action === 'sink-failure') check(r.error.message === 'output unavailable', 'sink error');
  } else if (cleanup) {
    check(live && r.reason === 'cancelled' && r.code === 0 && !r.forced, 'early leader exit');
    check(graceElapsed >= 620, 'descendant grace cut short');
    const expected = process.platform !== 'win32' ? 'unix-sweep' :
      action === 'cleanup-blocked' ? 'job-terminated' : 'job-empty';
    check(r.groupCleanup === expected, 'group outcome ' + r.groupCleanup);
  } else if (action === 'term') {
    check(live && r.reason === 'aborted' && !r.forced && r.signal === 'SIGTERM' && r.signalNumber === 15, 'group SIGTERM');
  } else if (action === 'grace') {
    check(live && r.reason === 'cancelled' && !r.forced && r.code === 0, 'cooperative');
  } else if (action === 'root-exit') {
    check(r.reason === 'exit' && r.code === 17, 'leader exit');
  } else if (action === 'detach') {
    check(r.code === 17 && r.reason === 'timeout' && !r.forced, 'escaped pipe');
  } else if (action === 'flood') {
    check(live && peak <= 2 && pending === 0 && ticks >= 5, 'backpressure and responsiveness');
    const extra = process.platform === 'win32' ? 1 : 0;
    const size = 512 * 8192;
    for (const name of ['stdout', 'stderr']) {
      const stream = r[name], out = name === 'stdout';
      check(stream.bytes === size + (out ? 11 : 21) + extra && counts[name] === stream.bytes, 'byte count ' + name);
      check(stream.dropped === stream.bytes - 257 && stream.tail.length === 257, 'tail cap');
      check(String.fromCharCode(...stream.tail) === (out ? 'a'.repeat(252) + 'done\n' : 'b'.repeat(253) + 'end\n'), 'exact tail');
    }
    check(r.reason === 'exit' && r.code === 0, 'output completed');
  } else {
    check(action === 'apply' && live && r.reason === 'exit' && r.code === 0, 'state applied');
  }
  return { code: r.code, signal: r.signal, signalNumber: r.signalNumber, reason: r.reason, forced: r.forced, sweep: r.groupCleanup, graceElapsed, counts, peak, ticks };
}

console.log(JSON.stringify(action.startsWith('quota') ? await quota() : action === 'serial' ? await serial() : await job()));
