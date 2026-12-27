# Additional npm behaviors

Run `additional.py` separately from the [original 28 samples](README.md). This
runner locks 20 different packages, including each version, import mode and
expected result. Both groups use the same M4.4 scan and the same M3 and M4.3
archive locks. No package manager or internet access is needed. The
follow-redirects case uses an ephemeral IPv4 loopback server.

On Ubuntu x64, point `CACHE`, `SCAN`, `TOOL` and `CLI_SHA` at the populated
cache root, the original eco8-matrix/compatibility.json, the supplied Network
CLI and its independently recorded SHA-256. Pick a fresh `KIT` and `OUT`.

```sh
python3 -B scripts/m45/samples/additional.py --build --cache "$CACHE" \
  --scan "$SCAN" --tool "$TOOL" --tool-sha256 "$CLI_SHA" --kit "$KIT" --out "$OUT"
```

Use the identical kit and CLI on Windows x64. Choose a new output folder.

```powershell
python -B scripts/m45/samples/additional.py --cache $CACHE --scan $SCAN `
  --tool $TOOL --tool-sha256 $CLI_SHA --kit $KIT --out $OUT
```

The locked host Node runs the source for each case. Each candidate invocation
runs in a separate process with a ten-second deadline. The CLI runs the
source and the external QJB. The standalone APE runs directly. Both packaged
forms run outside the application source directory. The kit binds the driver,
probe, closure, CLI, QJB and APE identities.

Read `report.json` for per-form counts, records and source stack frames.
A `pass` needs the pinned Node result and an identical JSON value. A valid
Node control followed by a candidate exception or mismatched value is a
`gap`. An invalid control or missing result is `unknown`. Either outcome
makes the command exit nonzero. Keep the failing rows. The task-level result
counts individual API behaviors, with separate host and packaging evidence.

| Behavior | Packages |
| --- | --- |
| ANSI truncation and wide characters | fast-string-truncated-width |
| Delayed delivery, listener cleanup, pipe removal and byte ownership | delayed-stream, ee-first, on-finished, once, unpipe, safer-buffer |
| Redirects, forwarded hops, URL cache invalidation and decoded route parameters | follow-redirects, forwarded, parseurl, router |
| Gzip JSON middleware, malformed input, UTF-8 boundaries and body limits | body-parser, raw-body |
| Media suffixes, language and encoding preferences, case-insensitive response variation | media-typer, negotiator, vary |
| Log filters, descriptor copying, circular inspection and object identity | debug, merge-descriptors, object-inspect, side-channel |
