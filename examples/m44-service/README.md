# Loopback Hono service

Run the Ubuntu-built `service.com` with no arguments, using `bash service.com` on
Linux or `.\service.com` on Windows. Open the printed loopback URL. The packaged
page receives two server-sent events and links to `/hello/world?lang=en`.
The listener starts draining after 30 seconds.

- `GET /hello/:name?lang=...` returns the decoded name and language as JSON.
- `POST /echo` with `Content-Type: application/json` returns the submitted value
  under `data` with status 201. Invalid JSON returns 400 and other media types
  return 415. The adapter buffers up to 64 KiB and rejects larger bodies with
  413 before dispatch, subject to the runtime parser's own limits.
- `GET /error` exercises Hono's 500 handler. Unmatched routes return JSON 404.
  Middleware adds `x-service: qaplet` to Hono responses.
- `GET /events` normally sends two frames 500 ms apart. A nonempty first argument
  enables test mode and authorizes `POST /shutdown` with that value in
  `x-shutdown-key`. The test reads the first frame before requesting shutdown.
  The second frame waits up to five seconds for the request to stop the listener.
  The server logs listener shutdown, the `/events` response's `finish` event
  and the `server.close()` callback in that order. The driver checks this order
  and clean process exit. It separately verifies that the client reads the
  second frame and reaches the end of the HTTP body. The server's `finish`
  event alone cannot confirm client receipt.

[adapter.mjs](adapter.mjs) accepts a Web Request handler returning a Response
or a promise of one. It uses a fixed loopback origin and leaves connection
framing to `node:http`. M4.3 cannot construct a Response from a user-supplied
ReadableStream. The example's `streamResponse` associates an async iterable of
strings or byte views with a Response in a WeakMap. Return that same object
through middleware. Cloning it loses the associated producer.

## Offline check

Run [the driver](../../scripts/m44/hono/run.py) from the checkout root.
It validates the original Hono 4.10.8 archive against the
[M4.3 integrity lock](../../scripts/m43/npm/inputs.json) and extracts it unchanged
into each run's source directory. Use a new output directory per run and a new
artifact directory per build. Set `ROOT` to the physical main workspace.

On Ubuntu the supplied Network CLI packs the service, inspects the QJB
(`inspect.log` contains JSON), verifies portability and compiles the APE.
The driver then checks all three modes.

```sh
ROOT=/mnt/d/Workspace/dairn/qaplet
python3 -B scripts/m44/hono/run.py --build \
  --tool "$ROOT/out/m43/trial/qaplet-one.com" --cache "$ROOT/.cache/m43/npm" \
  --artifacts "$ROOT/out/m44/ze6/artifacts" --out "$ROOT/out/m44/ze6/linux"
```

On Windows, consume the same artifacts and compare their SHA-256 digests,
the CLI, the example, the runner and the locked inputs with the build manifest.

```powershell
$ROOT = 'D:/Workspace/dairn/qaplet'
python -B scripts/m44/hono/run.py `
  --tool "$ROOT/out/m43/trial/qaplet-one.com" --cache "$ROOT/.cache/m43/npm" `
  --artifacts "$ROOT/out/m44/ze6/artifacts" --out "$ROOT/out/m44/ze6/windows"
```

The driver writes `report.json` and separate process logs under each output
directory. It runs QJB and APE from separate directories without the source
tree in the working directory. These are focused development checks.
