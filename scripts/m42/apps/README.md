# M4.2 loopback mirror

Manual development regression. Requires Python 3.10+, the OpenSSL CLI and a network-enabled qaplet-one.com. Run from the repository root with fresh output directories. Use --repo PATH if the runner lives outside scripts/m42/apps.

Build and exercise the kit on Ubuntu (add `--scratch /var/tmp` on WSL).

```sh
python3 -B scripts/m42/apps/run.py --tool out/m41/reviewed/qaplet-one.com --build --artifacts out/mirror-kit --out out/mirror-linux
```

Consume the same kit on Windows.

```powershell
python -B scripts/m42/apps/run.py --tool out/m41/reviewed/qaplet-one.com --artifacts out/mirror-kit --out out/mirror-windows
```

For another runtime supply its path in both commands and use a fresh kit. The consumer checks SHA-256 of the runtime, main.mjs, QJB and APE against identity.json. Keep main.mjs byte-identical across hosts. Packaging includes only main.mjs. The runner supplies a disposable CA and arguments in a fresh directory per mode. Each child has a 15 second timeout.

- The M4 credentials helper and M4.1 TLS fixture provide a TLS 1.3 origin on 127.0.0.1. The application uses localhost for certificate verification. All listeners use ephemeral loopback ports.
- The origin closes the first alpha response after 8192 bytes. The application must detect the interrupted body, delete the partial file and restart once. The two successful transfers each send an initial segment and wait until both are in flight. The application hashes multiple chunks as it writes each file. Python independently reads and hashes both files.
- The application serves its catalog through three GETs on one connection. It checks socket reuse and counts accepted connections. Three more clients must reach the watch endpoint before any gets a reply. An EventSource reads three ordered notifications, which the application relays over WebSocket before a normal close handshake.
- Each launch must return the exact JSON line independently constructed in Python, including the discarded byte count and connection counts. Compare summary.json across hosts. The output also contains meta.json, command records, raw stdout and stderr, TLS traces and file hashes. Temporary keys and downloads are discarded.

This short check does not measure throughput or endurance.
