/* SPDX-License-Identifier: MIT */
(function (EventEmitter, makeStream, defer, start) {
  const apply = Reflect.apply;
  const then = Promise.prototype.then;
  const once = EventEmitter.prototype.once;
  const emit = EventEmitter.prototype.emit;
  const isArray = Array.isArray;
  let connect;

  class ChildProcess extends EventEmitter {
    #process;
    constructor() {
      super();
      this.pid = undefined;
      this.exitCode = null;
      this.signalCode = null;
      this.stdin = this.stdout = this.stderr = null;
      this.stdio = [];
    }
    ref() { this.#process?.ref(); return this; }
    unref() { this.#process?.unref(); return this; }

    static {
      connect = (child, native, pipes) => {
        child.#process = native;
        child.pid = native.pid;
        const endpoints = [native.stdin, native.stdout, native.stderr];
        const streams = [child.stdin, child.stdout, child.stderr];
        let remaining = streams.length + 1;
        const closed = () => {
          if (--remaining === 0) apply(emit, child, ['close', child.exitCode, child.signalCode]);
        };
        for (let i = 0; i < streams.length; ++i) {
          pipes[i][1](endpoints[i]);
          apply(once, streams[i], ['close', closed]);
        }
        defer(() => apply(emit, child, ['spawn']));
        apply(then, native.exited, [
          status => defer(() => {
            child.exitCode = status.exitCode;
            child.stdin.destroy();
            apply(emit, child, ['exit', child.exitCode, child.signalCode]);
            // After exit, discard unconsumed output so its pipes can reach EOF.
            if (!child.stdout.destroyed && child.stdout.readableFlowing === null) child.stdout.resume();
            if (!child.stderr.destroyed && child.stderr.readableFlowing === null) child.stderr.resume();
          }),
          error => defer(() => {
            child.stdin.destroy();
            child.stdout.destroy();
            child.stderr.destroy();
            apply(emit, child, ['error', error]);
          })
        ]);
        apply(then, native.closed, [() => defer(closed)]);
      };
    }
  }

  function spawn(file, args = []) {
    if (typeof file !== 'string' || !file || file.includes('\0') || !isArray(args))
      throw TypeError('Invalid spawn file or arguments');
    const argv = [file];
    for (let i = 0; i < args.length; ++i) argv[i + 1] = String(args[i]);
    const child = new ChildProcess();
    const pipes = [];
    let native;
    try {
      for (let i = 0; i < 3; ++i) pipes[i] = makeStream(i, null, false, true);
      native = start(file, argv);
    } catch (error) {
      for (let i = 0; i < pipes.length; ++i) pipes[i][0].destroy();
      throw error;
    }
    child.stdin = pipes[0][0];
    child.stdout = pipes[1][0];
    child.stderr = pipes[2][0];
    child.stdio = [child.stdin, child.stdout, child.stderr];
    connect(child, native, pipes);
    return child;
  }

  return { ChildProcess, spawn };
})
