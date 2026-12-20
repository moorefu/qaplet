# Express source checks on Windows

Run from the worktree root in PowerShell. Use a fresh output directory each time.

```powershell
$root = 'D:/Workspace/dairn/qaplet'
python -B scripts/m45/express/check.py --cache "$root/.cache/m43/npm" `
  --node "$root/.cache/node-oracle/v24.21.0/executables/win-x64/node.exe" `
  --tool "$root/out/m44/eco8/qaplet-one.com" --overlay `
  --out "$root/out/m45/stack45/replay"
```

The runner reuses M4.3 offline archive verification, materialization, process
limits and the unchanged Express 5.1.0 fixture. Each mode runs in a fresh
process. The optional overlay evaluates the current Network compatibility
factory with isolated unused inputs before importing each test. Only its
change to Error affects the application. Omit `--overlay` for a CLI containing
the new factory. The runner records stdout, stderr, exits, input digests and
a summary. Any failing mode gives a nonzero exit, including the old CLI.

## Windows observations with M4.4 eco8

| Check | Node v24.21.0 | eco8 | eco8 with JS overlay |
| --- | --- | --- | --- |
| Existing capture fixture | pass | pass | pass |
| Structured stack fixture | pass | fail | pass |
| Locked Express example | pass | fail | fail |
| depd caller and res.end route | pass | fail | pass |
| res.send with error middleware | pass | fail | fail |
| ETag and response header operations | pass | fail | fail |

- The original M4.4 trace stops at `depd/index.js:268:34` with
  `TypeError: not a function`. depd 2.0.0 calls `getFileName()` on a string
  character after slicing the raw capture.
- With the overlay, the route verifies the caller and returns
  `200 hello qaplet` via `res.end()`. The unchanged example still exits 1
  with `qaplet: code=7 not a function`. The separate send diagnostic locates
  `TypeError: not a function` at `express/lib/response.js:702:3` from
  `send` at `135:20`. The response lacks `getHeader`.
- Independent probes find `removeHeader` absent and setting Content-Length
  throws `Error: Framing managed by server`. The default Express ETag
  generator calls `createHash('sha1')` in `etag/index.js:47:16` and gets
  `TypeError: Only SHA-256, SHA-384 and SHA-512 without options are supported`.

## Scope

Only explicit `Error.captureStackTrace` in the optional Network factory
supports lazy formatting. The engine still captures the full text before
the JS limit applies. Ordinary thrown errors retain QuickJS formatting.
Names and paths are unescaped, so unusual delimiters can be ambiguous.
The adapter recognizes QuickJS's `<input>` marker for eval and has no
receiver, function identity for inspection, or eval origin. The native
capture still selects the cutoff by function identity. This source run
does not verify embedded initialization, packaged applications or other hosts.
