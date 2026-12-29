# Controlled local tasks

Run one executable and its arguments without a shell. This example forwards
stdout and stderr as independent byte streams and prints one final JSON
record on its own line on stderr. When the command does not end stderr
with a newline the CLI adds one before the record. This separator is
excluded from stderrBytes. Choose a noninteractive command. A trusted application can
import `startTask` from `task.mjs` and route the output elsewhere.

## Try it

Use a Qaplet build that advertises `spawn.qapletProcessGroup === true`
and the `spawn.qapletGroupGrace` function.
Older runtimes can silently ignore unknown spawn options, so the helper
checks both capabilities before starting any executable.

From the repository root, with Python 3 installed, choose a fresh scratch
directory. The three-level fixture models a local configuration run. Its
coordinator starts an agent, which starts an executor. The executor writes
only a test state file in that directory.

```sh
work=$(mktemp -d)
bash ./qaplet.com run --compat=node examples/controlled-process/main.mjs -- \
  10000 500 /usr/bin/python3 -I -B examples/controlled-process/worker.py apply "$work"
cat "$work/planned-state.txt"
```

On Windows, supply the path to a real Python installation.

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
$python = (Get-Command python.exe).Source
.\qaplet.com run --compat=node examples/controlled-process/main.mjs -- 10000 500 $python -I -B examples/controlled-process/worker.py apply $work.FullName
Get-Content (Join-Path $work.FullName planned-state.txt)
```

The CLI accepts `TIMEOUT_MS GRACE_MS FILE [ARG ...]`. Replace `apply` with
`timeout` in a fresh directory and use `1600 120` to exercise forced
termination. Timeout exits with 124, other execution errors and signals
with 1, and ordinary completion propagates the direct child's exit code.
The summary includes the termination reason, native signal number, forced
termination request and stream byte counts. A successful graceful stop may
return code 0 even though the request was cancelled.

## Live log and cancellation demo

The self-contained demo needs a Qaplet CLI with process group support.
It runs the same module as a worker, sends UTF-8 progress and diagnostics
in separate writes, and keeps an independent streaming decoder per pipe.
Each output event is printed as one JSON line. On Linux it invokes Bash
with the APE path as a script argument. It passes no shell command string.

~~~sh
bash ./qaplet.com run --compat=node examples/controlled-process/live.mjs -- finish
bash ./qaplet.com run --compat=node examples/controlled-process/live.mjs -- cancel
~~~

On Windows use the same arguments after .\qaplet.com in PowerShell.
The finish run reports exit. The cancel run uses AbortController after
the final progress message, requests immediate group termination and
reports aborted. Both return zero after checking output and cleanup.
The worker uses a fallback timeout to bound the demonstration.

Package a directory containing only live.mjs and task.mjs with
qaplet pack demo --entry live.mjs -o live.qjb, then compile it with
qaplet compile live.qjb -o live.com. Pass finish or cancel directly
to the standalone app.

## Reuse from JavaScript

```js
import { startTask } from './task.mjs';

const control = new AbortController();
const task = startTask(python, ['-I', '-B', worker, 'grace', work], {
  signal: control.signal, timeout: 10000, graceMs: 1000,
  stopLine: 'stop', tailBytes: 4096,
  onOutput(name, bytes) {
    if (name === 'stdout' && bytes.length) control.abort();
  }
});
const result = await task.done;
```

* `startTask` returns `{ pid, cancel, done }`. A pre-aborted signal throws
  before spawn. Invalid arguments, admission limits and unsupported hosts
  can also throw synchronously. If controller setup fails after spawn,
  the helper removes its subscriptions, requests SIGKILL for the group,
  destroys the pipes and rethrows the setup error. The Runtime retains
  responsibility for asynchronous reaping. OS spawn errors appear in the
  result, with no valid PID. `cwd` and replacement `env` follow Qaplet spawn.
* `cancel()` requests cancellation once. `done` resolves after child close
  with `reason` (exit, timeout, aborted, cancelled or error), `forced`,
  `code`, `signal`, `signalNumber`, `error`, `pid`, `stdout` and `stderr`.
  Exit status describes the direct child. `forced` reports acceptance of
  an explicit SIGKILL request from the JS controller. Check the separate
  `groupCleanup` field for the native sweep after leader exit. In particular,
  `forced: false` can still accompany termination of surviving descendants.
* `timeout` defaults to 0 (disabled). `graceMs` defaults to 1000. Both
  accept integers from 0 to 2147483647. Host execution budgets still apply.
  A nonzero grace period sends a configured line (up to 1024 UTF-16 units,
  no CR/LF) followed by EOF, or otherwise signals the Unix group with
  SIGTERM and uses stdin EOF on Windows. With zero grace or after expiry the
  helper requests SIGKILL and closes remaining read pipes. The input pipe
  stays open until cancellation or child exit. On cancellation the controller
  reserves the full grace interval for the group before sending the stop
  request. Even if the leader alone exits promptly, completion can take
  the full interval. Runtime shutdown overrides this delay.
* Each output contains `bytes`, `tail` and `dropped`. The byte ring retains
  at most `tailBytes` per stream (default 16384, maximum 1048576, zero
  disables retention). A snapshot can split UTF-8. The helper pauses each
  stream until its callback settles, allowing one pending chunk per stream
  in addition to the Runtime's bounded stream and pipe queues. A rejected
  sink stops the task. Cancellation stops forwarding, releases backpressure
  and stops waiting on user promises. The tails count only delivered bytes.
  Async callbacks remain responsible for their own resources.
* Only pass trusted executables and arguments. Process ownership is a
  lifecycle mechanism. It provides no security or filesystem isolation.

## Ownership and platform limits

The extension is opt-in for `node:child_process` spawn and execFile.
`detached`, IPC and shell invocation remain unsupported. The public C
SDK spawn API and default Node spawn still manage only the direct child.
`unref()` changes loop liveness, never ownership. The example implements
timeouts, escalation, retention and output policy in JavaScript. A JS PID
walk cannot atomically include descendants created before admission.

For lower-level use, `spawn.qapletGroupGrace(child, ms)` arms a single
deferred cleanup before a cooperative stop. It accepts positive integer
milliseconds through 2147483647 and returns false for an ordinary child,
a missing native process, a completed child or a group that has already
accepted SIGKILL. An armed grace period cannot be extended. Arming it
neither stops the child nor schedules a kill for a still-running leader.
The JS caller owns escalation. Without an
armed deadline the waiter sweeps the group immediately on leader exit.
The monotonic deadline keeps the Job or unreaped leader alive until the
sweep, releasing the Runtime mutex during the wait. An accepted
`child.kill('SIGKILL')` bypasses the delay and permanently closes grace
admission for that task. Once the waiter observes leader exit and begins
waiting, `kill()` returns false and the original deadline still applies.
Runtime shutdown interrupts that wait independently.

`child.qapletGroupCleanup` supplies the result's `groupCleanup` field.
`job-empty` means the Job needed no termination request. `job-terminated`
records an accepted TerminateJobObject request. Windows accounting can
still include a recently exited leader. `unix-sweep` records a group signal
attempt, including ESRCH for an empty group. These values do not count
killed descendants or prove their individual exit statuses. The field is
unavailable on startup or cleanup failure.

On Windows x64, a controlled process starts suspended. A private,
non-inheritable Job has kill-on-close set and no breakaway flag. Assignment
precedes resume. A blocked assignment, missing API or resume error fails
startup and rolls back the child. One additional handle is charged against
the existing native limit. At cleanup the existing wait helper terminates
remaining Job members and checks active counts for up to 200 ten-millisecond
intervals outside the Runtime mutex. Failure is reported as a cleanup error.
A Windows force request can report `SIGKILL` in `signalCode` and the task's
`signal` field for Node compatibility. Windows supplies no native signal,
so `qapletSignalNumber` and the task's `signalNumber` are null. Windows
SIGTERM remains unsupported. An OS broker executing work outside the Job
is beyond its scope.

On Unix the child calls setpgid before exec. Group signals use its PGID
only while the leader's identity is retained. The waiter requests SIGKILL
for remaining group members before reaping the leader. If the direct child
moves to a different group, termination still targets that child and its
original group. The Runtime never signals the new group as a whole.
The two group result fields are read-only and available at exit. Other
processes reap their own children. Descendants in a separate group can escape, and
a hard crash of the Unix host cannot run Runtime cleanup. Use a finite
timeout if an escaped writer could keep a pipe open. On group-enabled
children `qapletSignalNumber` also records native signals outside the
SIGTERM/SIGKILL name subset. Only Windows x64 and Linux x64 have been
exercised here.

The existing process helper threads, IO endpoints, owner delivery and
shutdown barriers still apply. JS close does not certify that worker
threads have joined or that the Runtime is quiescent. No new public C
flags, external service, polling daemon or registration are required.

## Build and verify

Ubuntu packaging, using a fresh output directory and a Qaplet tool with
an embedded app host, needs just the two JS files. The external worker is
a demonstration payload. The compiled app can run other local commands.

```sh
mkdir -p out/task/source
cp examples/controlled-process/*.mjs out/task/source/
bash ./qaplet.com pack out/task/source -o out/task/task.qjb
bash ./qaplet.com verify out/task/task.qjb --portable
bash ./qaplet.com compile out/task/task.qjb -o out/task/task.com
bash out/task/task.com 3000 250 /usr/bin/python3 -I -c 'print(42)'
python3 -B scripts/controlled_process.py --tool ./qaplet.com --app out/task/task.com
```

On Windows use `python -B scripts/controlled_process.py --tool .\qaplet.com --app .\task.com`.
The harness requires Python 3 with pip. It builds a tiny wheel from local
literals and installs it under a temporary target with no index or
dependencies. It imports the installed module, checks process lifetimes
and verifies byte totals, exact tails, backpressure and repeated execution.
The quota cases exhaust real Runtime listeners and release one, five or
six slots before starting a task. The cleanup cases check a descendant
finishing its final write after the leader exits, a blocked descendant
and an explicit Runtime exit during a long grace period.
The Linux harness becomes a subreaper only for its own disposable fixtures
and waits on recorded IDs. The ordinary and detached negative controls
finish independently. The optional `--case` narrows a run, for example
`--case pip` or `--case root-exit`.

Regenerate the embedded JS and capability outputs together using
`scripts/embed_node_process.py` and `scripts/capabilities.py`. Both support
`--check`. To roll back, remove the opt-in callers, restore the native and
JS sources, matrix and generator together, then regenerate and rebuild.
