/* SPDX-License-Identifier: MIT */
(function (EventEmitter, makeStream, defer, start, windows, maximumArgs) {
  const apply = Reflect.apply;
  const then = Promise.prototype.then;
  const once = EventEmitter.prototype.once;
  const emit = EventEmitter.prototype.emit;
  const isArray = Array.isArray;
  const toString = String;
  let connect;

  class ChildProcess extends EventEmitter {
    #process;
    constructor() {
      super();
      this.pid = undefined;
      this.killed = false;
      this.exitCode = null;
      this.signalCode = null;
      this.stdin = this.stdout = this.stderr = null;
      this.stdio = [];
    }
    ref() { this.#process?.ref(); return this; }
    unref() { this.#process?.unref(); return this; }
    kill(signal = 'SIGTERM') {
      let number;
      if (signal === 'SIGTERM' || signal === 15) {
        if (windows) unsupported('SIGTERM');
        number = 15;
      } else if (signal === 'SIGKILL' || signal === 9) number = 9;
      else unsupported('kill signal');
      if (!this.#process?.kill(number)) return false;
      this.killed = true;
      return true;
    }

    static {
      connect = (child, native, pipes, file, args) => {
        if (!native.startupError) child.#process = native;
        child.pid = native.pid;
        const endpoints = [native.stdin, native.stdout, native.stderr];
        const streams = [child.stdin, child.stdout, child.stderr];
        let remaining = 1;
        const closed = () => {
          if (--remaining === 0) apply(emit, child, ['close', child.exitCode, child.signalCode]);
        };
        for (let i = 0; i < streams.length; ++i) {
          if (!pipes[i]) continue;
          ++remaining;
          pipes[i][1](endpoints[i]);
          apply(once, streams[i], ['close', closed]);
        }
        if (native.startupError) {
          const error = native.startupError;
          error.syscall = 'spawn ' + file;
          error.path = file;
          error.spawnargs = args;
          defer(() => {
            child.exitCode = error.errno;
            for (const stream of streams) stream?.destroy();
            apply(emit, child, ['error', error]);
            closed();
          });
          return;
        }
        defer(() => apply(emit, child, ['spawn']));
        apply(then, native.exited, [
          status => defer(() => {
            child.signalCode = status.signal === 15 ? 'SIGTERM' : status.signal === 9 ? 'SIGKILL' : null;
            child.exitCode = child.signalCode ? null : status.exitCode;
            streams[0]?.destroy();
            apply(emit, child, ['exit', child.exitCode, child.signalCode]);
            // After exit, discard unconsumed output so its pipes can reach EOF.
            for (let i = 1; i < streams.length; ++i) {
              const output = streams[i];
              if (output && !output.destroyed && output.readableFlowing === null) output.resume();
            }
          }),
          error => defer(() => {
            for (const stream of streams) stream?.destroy();
            apply(emit, child, ['error', error]);
          })
        ]);
        apply(then, native.closed, [() => defer(closed)]);
      };
    }
  }

  function invalid(code, message) {
    const error = new TypeError(message);
    error.code = code;
    throw error;
  }
  function unsupported(option) {
    const error = new Error('Unsupported child_process option: ' + option);
    error.code = 'ERR_QAPLET_UNSUPPORTED';
    throw error;
  }
  function route(value) {
    if (value == null || value === 'pipe') return 0;
    if (value === 'inherit') return 1;
    if (value === 'ignore') return 2;
    return unsupported('stdio');
  }
  function spawn(file, args, options) {
    if (typeof file !== 'string') invalid('ERR_INVALID_ARG_TYPE', 'Spawn file must be a string');
    if (!file || file.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid executable file');
    if (args != null && !isArray(args)) {
      if (typeof args !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn arguments must be an array');
      options = args;
      args = null;
    }
    if (options != null && typeof options !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn options must be an object');
    options ??= {__proto__: null};
    for (const key of ['detached', 'shell', 'windowsVerbatimArguments', 'windowsHide'])
      if (options[key] !== undefined && options[key] !== false) unsupported(key);
    for (const key of ['argv0', 'uid', 'gid', 'timeout', 'killSignal', 'signal'])
      if (options[key] !== undefined) unsupported(key);
    const cwd = options.cwd;
    if (cwd != null && typeof cwd !== 'string') invalid('ERR_INVALID_ARG_TYPE', 'Spawn cwd must be a string');
    if (cwd?.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid spawn cwd');
    const modes = options.stdio;
    if (isArray(modes) && modes.length > 3) unsupported('stdio');
    const stdio = isArray(modes) ? [route(modes[0]), route(modes[1]), route(modes[2])] :
      [route(modes), route(modes), route(modes)];
    let env = options.env, environment;
    if (env != null) {
      if (typeof env !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn env must be an object');
      environment = {__proto__: null};
      const names = [];
      for (const name in env) names[names.length] = name;
      if (windows) names.sort();
      const seen = {__proto__: null};
      for (const name of names) {
        const key = windows ? name.toUpperCase() : name;
        const value = env[name];
        if (seen[key] || value === undefined) continue;
        if (!name || name.includes('=') || name.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid environment key');
        seen[key] = true;
        const text = toString(value);
        if (text.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid environment value');
        environment[name] = text;
      }
    }
    const length = args?.length ?? 0;
    if (length > maximumArgs) {
      const error = new RangeError('Too many child arguments');
      error.code = 'ERR_QAPLET_LIMIT';
      throw error;
    }
    const argv = [file];
    const passed = [];
    for (let i = 0; i < length; ++i) {
      const value = toString(args[i]);
      if (value.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid spawn argument');
      argv[i + 1] = passed[i] = value;
    }
    const child = new ChildProcess();
    const pipes = [];
    let native;
    try {
      for (let i = 0; i < 3; ++i) if (stdio[i] === 0) pipes[i] = makeStream(i, null, false, true);
      native = start(file, argv, cwd, environment, stdio);
    } catch (error) {
      for (let i = 0; i < pipes.length; ++i) pipes[i]?.[0].destroy();
      throw error;
    }
    child.stdin = pipes[0]?.[0] ?? null;
    child.stdout = pipes[1]?.[0] ?? null;
    child.stderr = pipes[2]?.[0] ?? null;
    child.stdio = [child.stdin, child.stdout, child.stderr];
    connect(child, native, pipes, file, passed);
    return child;
  }

  return { ChildProcess, spawn };
})
