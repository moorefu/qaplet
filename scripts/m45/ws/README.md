# Offline ws interoperability

Run from the checkout root with a fresh output directory. Supply the pinned host
Node executable and an existing Network CLI. The runner uses the M4.3 lock and
offline archive checks for ws 8.18.3. It needs no installation or build.

```powershell
$r = 'D:/Workspace/dairn/qaplet'
python -B scripts/m45/ws/check.py --cache "$r/.cache/m43/npm" `
  --node "$r/.cache/node-oracle/v24.21.0/executables/win-x64/node.exe" `
  --tool "$r/out/m45/dev1/qaplet-one.com" --out "$r/out/m45/ws45/replay"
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

Both peers must exit successfully with the expected output. Inspect
`summary.json`, `inputs.json` and each `source/<case>/result.json` alongside
endpoint stdout, stderr and any uncaught exception stacks. A peer can report
abnormal close 1006 when its counterpart throws. Check both sides.
Any failed case makes the runner exit nonzero. This is a short development
check. The existing Upgrade and locked npm trials remain separate.
