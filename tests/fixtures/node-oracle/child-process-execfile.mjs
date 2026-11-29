import childProcess, { ChildProcess, execFile } from 'node:child_process';

const [mode, file, ...args] = process.argv.slice(2);
let completed = false;
function check(condition, label) { if (!condition) throw Error(label); }
function pass() {
  completed = true;
  process.stdout.write('execFile: ' + mode + '\n');
}

if (mode === 'success') {
  check(childProcess.execFile === execFile, 'named/default identity');
  let exited = false, calls = 0;
  const child = execFile(file, args, { encoding: 'buffer' }, (error, stdout, stderr) => {
    check(exited && error?.code === 37 && ++calls === 1, 'exit before callback with status');
    check(Buffer.isBuffer(stdout) && String([...stdout]) === '73,0,255,78,10', 'captured stdout');
    check(Buffer.isBuffer(stderr) && String([...stderr]) === '69,0,254,82', 'independent stderr');
  });
  check(child instanceof ChildProcess, 'the managed ChildProcess is returned');
  child.stdin.end(Buffer.from([73, 0, 255, 78, 10]));
  child.on('exit', (code, signal) => { check(code === 37 && signal === null, 'exit status'); exited = true; });
  child.on('close', () => { check(calls === 1, 'callback before public close'); pass(); });
} else if (mode === 'abort' || mode === 'pre-abort') {
  const controller = new AbortController();
  const reason = new Error('stop requested');
  const preAborted = mode === 'pre-abort';
  if (preAborted) controller.abort(reason);
  let failure, spawned = false, exited = false, emitted = false, calls = 0;
  const child = execFile(file, args, {signal: controller.signal, encoding: 'buffer'}, (error, stdout, stderr) => {
    check(spawned && !exited && !emitted && ++calls === 1, 'early single cancellation callback');
    check(error instanceof Error && error.name === 'AbortError' && error.code === 'ABORT_ERR' &&
          error.cause === reason && error.cmd.startsWith(file), 'AbortError fields');
    check(String([...stdout]) === (preAborted ? '' : '82,0,1,255,84,10') && !stderr.length,
          'already-captured abort output');
    failure = error;
  });
  child.on('spawn', () => { spawned = true; });
  child.on('error', error => { check(error === failure, 'callback and error share the error'); emitted = true; });
  child.on('exit', (code, signal) => {
    check(emitted && calls === 1 && code === null &&
          (signal === 'SIGTERM' || (process.platform === 'win32' && signal === 'SIGKILL')), 'Abort exit order');
    exited = true;
  });
  child.on('close', () => { check(exited && emitted && calls === 1, 'Abort close order'); pass(); });
  if (!preAborted) child.stdout.once('data', () => controller.abort(reason));
} else if (mode === 'timeout') {
  const controller = new AbortController();
  let exited = false, calls = 0;
  const child = execFile(file, args, {timeout: 500, killSignal: 'SIGKILL', signal: controller.signal}, (error, stdout, stderr) => {
    check(exited && ++calls === 1, 'timeout settled once after native exit');
    check(error instanceof Error && error.code === null && error.killed && error.signal === 'SIGKILL', 'timeout error');
    check(stdout === 'R' && stderr === '', 'partial output survived timeout');
    controller.abort();
  });
  child.on('error', error => { throw error; });
  child.on('exit', (code, signal) => { check(code === null && signal === 'SIGKILL', 'timeout native exit'); exited = true; });
  child.on('close', () => { check(calls === 1, 'timeout close order'); pass(); });
} else if (mode === 'completion') {
  const controller = new AbortController();
  let exited = false, calls = 0;
  const child = execFile(file, args, {timeout: 1000, killSignal: 'SIGKILL', signal: controller.signal}, (error, stdout, stderr) => {
    check(exited && ++calls === 1 && error?.code === 37 && !error.killed && error.signal === null, 'completion wins');
    check(stdout === 'I\0�N\n' && stderr === 'E\0�R', 'default utf8 output');
  });
  child.stdin.end(Buffer.from([73, 0, 255, 78, 10]));
  child.on('error', error => { throw error; });
  child.on('exit', () => { exited = true; controller.abort(); });
  child.on('close', () => { check(calls === 1, 'completion close order'); pass(); });
} else if (mode === 'boundary' || mode === 'overflow') {
  let calls = 0;
  const overflow = mode === 'overflow';
  const child = execFile(file, args, { encoding: 'buffer', ...(overflow ? {maxBuffer: 70000, killSignal: 'SIGKILL'} : {}) },
    (error, stdout, stderr) => {
      calls++;
      check(Buffer.isBuffer(stdout) && stdout.length === (overflow ? 70000 : 1048576), 'stdout boundary');
      for (let i = 0; i < stdout.length; i++) check(stdout[i] === i % 256, 'ordered stdout prefix');
      if (overflow) {
        check(error instanceof RangeError && error.code === 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER' &&
              error.message.includes('stdout'), 'stdout maxBuffer error');
        check(['', 'R'].includes(stderr.toString()), 'independently acquired stderr');
      } else check(error?.code === 37 && stderr.toString() === 'RD', 'stderr has a separate maxBuffer');
    });
  child.on('close', () => { check(calls === 1, 'maxBuffer close order'); pass(); });
} else if (mode === 'stderr' || mode === 'zero' || mode === 'unicode') {
  const limits = mode === 'stderr' ? {maxBuffer: 3} : mode === 'zero' ? {maxBuffer: 0} : {};
  let calls = 0;
  const child = execFile(file, args, {killSignal: 'SIGKILL', ...limits}, (error, stdout, stderr) => {
    check(++calls === 1, 'one encoded result');
    if (mode === 'unicode') {
      check(error === null && stdout === 'O' && stderr === 'é漢🙂', 'complete multibyte output');
    } else {
      check(error instanceof RangeError && error.code === 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER', 'encoded maxBuffer');
      if (mode === 'stderr') check(error.message.includes('stderr') && stdout === 'O' && stderr === 'é漢\ud83d',
                                   'stderr truncates in UTF-16 units after counting bytes');
      else check(error.message.includes('stdout') && stdout === '' && stderr === '', 'zero maxBuffer');
    }
  });
  if (mode !== 'zero') child.stdout.once('data', () => child.stdin.end());
  child.on('close', () => { check(calls === 1, 'Unicode capture before close'); pass(); });
} else if (mode === 'broken') {
  const controller = new AbortController();
  let writes = 0, errors = 0, calls = 0;
  const child = execFile(file, args, {signal: controller.signal}, (error, stdout, stderr) => {
    check(error?.code === 'ABORT_ERR' && stdout === 'R' && stderr === '' && ++calls === 1, 'broken pipe partial output');
  });
  function broken(error) {
    check(error?.code === 'EPIPE' && typeof error.errno === 'number' && error.syscall === 'write', 'stdin error fields');
    if (writes && errors) controller.abort();
  }
  child.stdin.on('error', error => { errors++; broken(error); });
  child.stdout.once('data', () => child.stdin.write('Z', error => { writes++; broken(error); }));
  child.on('close', () => { check(writes === 1 && errors === 1 && calls === 1, 'broken pipe outcomes'); pass(); });
} else if (mode === 'missing') {
  let failure, calls = 0;
  const child = execFile(file, args, (error, stdout, stderr) => {
    check(error?.code === 'ENOENT' && error.errno === (process.platform === 'win32' ? -4058 : -2) &&
          error.syscall === 'spawn ' + file && error.path === file && String(error.spawnargs) === String(args) &&
          error.cmd === file + ' literal' && stdout === '' && stderr === '' && ++calls === 1, 'startup failure fields');
    failure = error;
  });
  child.on('spawn', () => { throw Error('missing child spawned'); });
  child.on('exit', () => { throw Error('missing child exited'); });
  child.on('error', error => { check(error === failure, 'startup error after callback'); });
  child.on('close', () => { check(calls === 1, 'startup close after callback'); pass(); });
}

process.on('exit', () => { if (!completed) process.exitCode = 1; });
