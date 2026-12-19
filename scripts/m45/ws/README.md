# Offline ws interoperability

Set `TOOL` to the absolute path of the supplied M4.5 Network CLI. Run in the checkout with the populated offline cache.

Run from the checkout root with a fresh output directory. Supply the pinned host
Node executable and an existing Network CLI. The runner uses the M4.3 lock and
offline archive checks for ws 8.18.3. It needs no installation or build.

```powershell
$r = (Get-Location).Path
python -B scripts/m45/ws/check.py --cache "$r/.cache/m43/npm" `
  --node "$r/.cache/node-oracle/v24.21.0/executables/win-x64/node.exe" `
  --tool $env:TOOL --out "$r/out/m45/extra-ws/replay"
```

Each case runs two processes with a shared ten-second deadline. The server
publishes its assigned IPv4 loopback port in the case directory. Both processes
load the same unmodified package with compression disabled. Each scenario runs
a Node pair first, then the CLI as client and as server against Node.

- `exchange` checks subprotocol selection, fragmented UTF-8 text, binary
  views, ping and automatic pong payloads in both directions, send callback
  order and a client-initiated normal close with a UTF-8 reason.
- `close` checks a server-initiated application close immediately after
  negotiation, independently of data delivery.
- `reject-path` requests a path outside the server's configured route. The
  server must reject the upgrade with HTTP 400 and close the socket without
  accepting a connection.
- `reject-protocol` has the server omit the requested subprotocol. The
  server accepts the connection, then observes abnormal close 1006. In both
  rejection cases the client must emit the specific handshake error followed
  by close 1006 with an empty reason, without opening or delivering data.
- `partial-to-client` and `partial-to-server` use the pinned package's
  `Sender.frame` and underlying `ws._socket` to split a single binary frame.
  The receiver acknowledges cumulative socket reads with reverse-direction
  ws messages. This forces distinct reads inside the base header, extended
  length, client mask (when present) and payload even on fast loopback.
  Only the completed frame may produce a message, followed by close 1000.
- `truncated-to-client` and `truncated-to-server` end the transport after
  the receiver acknowledges all but the last byte. Neither endpoint may
  emit a WebSocket error or deliver the incomplete message. Both must
  observe close 1006 with an empty reason.

The server checks for zero tracked clients and awaits both server close
callbacks. Both peers must exit successfully with the expected output.
The runner compares each endpoint's `*.events.json` with its Node control. Inspect
`summary.json`, `inputs.json` and each `source/<case>/result.json` alongside
endpoint stdout, stderr and any uncaught exception stacks. A peer can report
abnormal close 1006 when its counterpart throws. Check both sides.
If the server lacks `node:http.STATUS_CODES`, the original ws path rejection
can throw inside `abortHandshake` before sending HTTP 400. The runner lists
this outcome in `unsupported.json` and keeps it false in `summary.json`.
Any failed or unsupported case makes the runner exit nonzero. This is a short development
check. The existing Upgrade and locked npm trials remain separate.
