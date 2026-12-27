# Harbor Station

Run the self-contained `harbor.com` on Windows x64, or use
`bash ./harbor.com` on graphical Linux x64. Install Edge or Chrome on
Windows, Chrome or Chromium on Linux. Pass `--browser=/absolute/path` to
choose a browser. This example requires a working app window by default.
The application uses no external data or npm packages.

The static page embeds two days of synthetic weather readings. Move the
slider to inspect a reading. **Compare with API** regenerates all 28,800
readings locally and checks them against the page. Both the fixed-length
HTML and the chunked JSON exceed 1,381,552 bytes. **Close app** ends the
session. The application uses a private browser profile with a heartbeat.
Browser policy and unrelated browser network activity remain outside
the application’s control.

## Updating an existing application

For v0.3.0-alpha.3, replace your application's `source/http.mjs` with
the updated adapter and repack the application. Upgrading a CLI leaves
existing QJB and compiled application contents unchanged. Keep the
original session checks and pass both `handle` and `onClose` to
`createDesktop`. Never share the session URL or redirect it to logs.

## Prepare from the repository on Ubuntu

Use a verified Network CLI with Desktop support. Start in the repository
root with a fresh output directory. The generated page contains only the
fixed sample keys and numeric values from `samples.mjs`.

```sh
mkdir -p out/harbor/source
cp out/network/qaplet-one.com out/harbor/qaplet.com
cp examples/desktop-large/*.{mjs,html,js,css} examples/desktop-shared/http.mjs out/harbor/source/
cd out/harbor
(cd source && bash ../qaplet.com run --compat=node prepare.mjs)
```

## Pack or rebuild on Ubuntu

From the prepared directory or a verified extraction, choose fresh output
names if keeping an existing build. To regenerate the page, first move the
old `source/index.html` outside the source directory. The generator refuses
to overwrite existing files.

```sh
bash ./qaplet.com pack source -o harbor.qjb
bash ./qaplet.com inspect harbor.qjb --json
bash ./qaplet.com verify harbor.qjb --portable
bash ./qaplet.com compile harbor.qjb -o harbor.com
```

## Local checks

Use Python 3.10 or later. From the repository root, check the full adapter
matrix and a trusted build containing `source`, `qaplet.com`, `harbor.qjb`
and `harbor.com`. For the supplied developer archive use `--trial .`
from the extracted root. The checker runs these executables and scripts.
Validate the archive against the separate trusted digest before running it.
The private test pipe carries a single-use credential. Do not invoke
`--private-pipe` by hand.

```sh
python3 scripts/desktop/check_large.py --tool out/network/qaplet-one.com
python3 scripts/desktop/check_large.py --trial out/harbor
```
