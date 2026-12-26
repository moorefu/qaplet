# Qaplet Desktop Console

Extract the trial into a short, private, writable directory. Run from that directory.
On Windows x64 open `desktop.com` or run `.\desktop.com` in PowerShell.
On Linux x64 run `bash ./desktop.com` in a graphical session.
The single file contains Hono, scripts and assets. You can copy it by itself.
Use an installed Edge or Chrome on Windows and Chrome or Chromium on Linux.
The app needs neither npm nor an Internet connection. The launcher creates a
fresh profile for each attempt and requests Guest mode with sync and background
networking disabled. Browser or organization policy may override these requests.
The launcher cannot verify effective sync settings or prevent the browser's own
connections. If profile policy is uncertain, use CLI mode or manually open the
headless address in a trusted session.

The console shows live Qaplet resource counters and up to 60 engine memory
samples. Change the display name or sampling interval and select **Save settings**.
The file `qaplet-console-data/settings.json` remains in the working directory.
Each instance owns its browser profile and listener. Use separate working
directories for independent settings. **Start task** runs a local counter for
30 seconds. **Stop task** ends it early. **Close app** ends the service. Closing
the dedicated browser process also ends the service. The page renews an
owned browser's lease every 15 seconds. If no heartbeat arrives for three
minutes, the service closes. Reloads and ordinary browser timer throttling
fit within this interval. A suspended tab or device can exceed the deadline.

## Launch options

- `--mode=desktop` is the default app window. If the browser cannot start,
  Qaplet tries a regular window, then prints a private single-use address.
  Treat that address as a credential. Avoid redirecting it to logs. Each retry
  has a fresh launch URL. The first successful page load ends the retry loop.
- `--mode=browser` requests a regular window with a disposable profile.
- `--mode=headless` prints a one-time address. Open it locally, keep the
  new address private and select **Close app** to exit. A manually opened
  browser is not owned by Qaplet.
- `--mode=cli` prints a snapshot and exits.
- `--browser=/absolute/path/to/chrome` selects an executable.
  `--required` disables fallback. Opening the local page confirms an HTTP
  response, not a visible window or effective Guest policy.

Use only trusted browser executables and working directories. The launch URL
can be visible to local process inspectors. After a single redirect, access
is scoped by a fresh, private path. Never share URLs or grant untrusted
scripts access to the page. The service listens on IPv4 loopback. The trial
does not protect against other processes running as the same user. An abrupt
process termination can leave a temporary profile behind.

## Other supplied forms

Run `bash ./qaplet.com run --compat=node source/main.mjs -- --mode=desktop`
or `bash ./qaplet.com run desktop.qjb -- --mode=desktop`.
On Windows replace `bash ./qaplet.com` with `.\qaplet.com`. The bundled CLI
and external QJB are for development. The installed browser is not bundled.

## Rebuild the app offline on Ubuntu

Obtain the ZIP digest separately from the builder. Check it before extraction.
Use a **fresh** extraction for rebuilding. Leave the prepared `source/` tree
unchanged. It includes Hono 4.10.8, its license, the shared HTTP adapter,
the settings module and the page assets. No package manager is needed.

Run these commands from the extraction root. The bundled CLI may be used to
rebuild this application. Rebuilding the CLI itself needs the matching
checkout and the project's locked build inputs.

```sh
set -eu
chmod +x qaplet.com desktop.com
bash ./qaplet.com run --compat=node source/main.mjs -- --mode=cli
bash ./qaplet.com pack source -o rebuilt.qjb
bash ./qaplet.com inspect rebuilt.qjb --json
bash ./qaplet.com verify rebuilt.qjb --portable
bash ./qaplet.com compile rebuilt.qjb -o rebuilt.com
cmp desktop.qjb rebuilt.qjb
cmp desktop.com rebuilt.com
```

Both comparisons must succeed. The CLI run creates a settings directory
outside `source/`. Avoid using this working copy for the exact inventory
check below. The portability check alone does not authenticate the package.

## Build from the integrated checkout

Use the Ubuntu network CLI with `qaplet:desktop`, the M4.5 Web Console
settings module and the pinned Hono archive. The packaging script creates
the prepared source tree, verifies portability and compiles the APE.
Start from a checkout with its locked build inputs and the verified
`.cache/m43/npm/hono-4.10.8.tgz` archive. Use a new output directory.

```sh
python3 scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/network
python3 scripts/desktop/build.py --tool out/network/qaplet-one.com \
  --cache .cache/m43/npm --out out/desktop
```

To verify a fresh extraction, obtain the trusted digest of `identity.json`
from the separate Ubuntu build receipt `out/desktop/identity.sha256`.
Verify before running the application in its own directory. The verifier
checks every member and rejects changes or additional files.

```sh
TRUSTED_IDENTITY_SHA256=$(cut -d ' ' -f 1 out/desktop/identity.sha256)
python3 scripts/desktop/check.py out/desktop/trial out/http-test \
  --identity-sha256 "$TRUSTED_IDENTITY_SHA256"
```
