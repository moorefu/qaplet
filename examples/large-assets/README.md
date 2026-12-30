# Offline installation and static resources

Use a matching **Installer** build with the candidate `qaplet:fs.openResource`
export. The [resource decision](../../docs/adr/0024-large-resource-windows.md)
preserves the existing SDK ABI and QJB format. A previous CLI can still
read ordinary old QJBs but does not provide this new API.

## Build on Ubuntu

Use a private, stable local directory. Start at the repository root with
matching `qaplet.com` and `app-host.com` in `out/bin/`. For the Desktop viewer, enable both Installer and Network. The offline build needs Python 3.10 or later and Bash.
Choose a fresh output directory for each build. Discard partial outputs on
any failure. The target machine needs only the resulting application and, if
selected, its matching data file.

```sh
python3 scripts/m7_assets.py out/bin/qaplet.com out/raster --raster panorama.gray
python3 scripts/m7_assets.py out/bin/qaplet.com out/salt --salt .cache/sources/salt-3006.23
python3 scripts/m7_assets.py out/bin/qaplet.com out/view --viewer panorama.gray --external
```

Each command produces one portable application. Copy `raster.com` or
`setup.com` to a writable private working directory. Keep it immutable and
verify the whole application's digest against a trusted source before use.
Intermediate QJBs for embedded builds lack the outer STORE payload and cannot
be run separately. On WSL use `bash ./raster.com` if direct APE execution is
unavailable. On Windows use `.\raster.com`.

## Read a large image

```sh
./raster.com info
./raster.com crop 8192 40 30 512 384 tile.pgm
./raster.com slice 65535 2048 part.bin
./raster.com verify
```

`crop` reads an 8-bit grayscale raster with no header or row padding. Supply
the original width in pixels, then X, Y, width, height and a new PGM filename.
Rows and columns start at zero. Maximum crop width is 262144. `slice` accepts
an arbitrary binary input with a byte offset, length and new output filename.
Outputs must be absent and the directory must stay private. Only consume them
after exit zero. A crash can leave an incomplete output. `info` verifies the
selected member's framing and reports the pinned identity. `verify` streams
and validates every byte. Neither operation decodes an image into memory.

## Read an indexed resource

Opt into the [Installer declarations](../../types/installer/qaplet-fs.d.ts) only with a matching CLI.
The generated `index.mjs` travels inside the trusted application. The name
selects an indexed member and never names an arbitrary host path.

```js
import {openResource} from 'qaplet:fs';
import index from './index.mjs';

const image = await openResource(index, 'data');
try {
  const bytes = await image.read(0n, Math.min(4096, image.info.size));
  console.log(String(image.info.offset), bytes.length);
} finally {
  await image.close();
}
```

Use nonnegative safe integer or BigInt byte ranges. The physical offset
is a BigInt. The bounded sizes are exact Numbers. `stream(start?, length?)`
is an async iterator. Breaking out does not close the resource. A returned
Buffer or a slice of it remains usable after close. Retained results are
the caller's responsibility. `stats()` measures completed transfers, resident
cache entries and reader activity, not OS page residency.

## Browse bytes locally

From the directory containing the matching data, run `bash ./viewer.com`
or `.\\viewer.com` on Windows. Each page requests up to 64 KiB. The canvas
maps bytes to colors from dark violet to yellow. Change the row width,
use Previous, Next or the slider, and point at a cell to read its logical
offset and value. The server accepts fixed routes only. No resource path
or user-supplied index is received from the browser. Close the window or
select Close. In `--mode=headless` use the private one-time URL printed in
your terminal. Select Close to end the session. Browser launch uses the
[Desktop restrictions](../../docs/development/desktop.md).

## Install Salt offline

Supply the original, unmodified `salt-3006.23-onedir-linux-x86_64.tar.xz`
and `salt-3006.23-onedir-windows-amd64.zip`. Both are included in a local test
application. Only the running platform's archive is read and installed.
The [Onedir transaction and Salt profile](../onedir-bootstrap/README.md)
still enforce the release digest, bounded extraction, path checks and health.
This example does not download or execute Salt, change services or configure
the system. Reserve space for the unpacked tree. The Installer reads directly from the
verified resource handle. Check the upstream redistribution terms before sharing any package.

```sh
./setup.com install box
./setup.com status box
./setup.com health box
```

Use a new simple directory name for installation. Repeated installation is
rejected. After an interruption use `./setup.com recover box` for the Onedir
journal. The installer reads the verified resource directly and closes every
opened reader on success or failure. A failed close is reported separately
from the original failure. Check the journal and inspect any unpublished
`v-*` directories before manual cleanup. The example targets Linux and Windows x64.

## Optional sidecar

Add `--external` to a build command to produce an application plus a ZIP64
`assets.qap`. Run from the directory containing that exact sidecar. Missing,
wrong-sized and corrupt resources fail closed. Rebuild the small application
to pin a new index when updating the data. There is no network fallback.
The embedded example conservatively rejects files approaching 2 GiB. The
sidecar builder caps total input at 8 GiB and existing QJB and Runtime limits
still apply. These are admission limits, not qualified support claims.

Within the trusted QJB index, SHA-256 binds each 256 KiB window plus the
whole resource. Only touched windows are checked for range reads. The reader
caches at most two verified windows and admits two in-flight reads per
instance. Each range result is a private copy of at most 256 KiB. Sequential reads
combine up to four complete windows into one 1 MiB result. Stream consumers
must release unwanted results. Closing stops new reads, waits for active
reads and retires the cache and file. Windows uses the existing bounded
FILEMAP reader. For an environment without mapping support, put
`--positional` before either application's command. Windows then uses
ReadFile with an explicit offset. POSIX uses pread in both modes. There is no
automatic retry on mapping, quota, integrity or I/O errors. Never replace,
mutate or truncate
inputs while they are in use. This is a targeted reader for generated layouts,
not a general ZIP extractor or a signature mechanism.

## Opt-in measurements

Prepare a dedicated test application on Ubuntu with a real file of at least
1 MiB. Add `--external` to exercise the sidecar. Copy each test directory
unchanged to each host. Use a new report path per run.

```sh
python3 scripts/m7_test.py prepare out/bin/qaplet.com out/read panorama.gray
python3 scripts/m7_test.py run out/read/check.com out/read-linux.json
```

The run command can select an already generated matching payload via
`--sidecar /absolute/path/to/assets.qap` without copying the resource.
Add `--positional` to the run command to measure non-mapped reads.
The harness targets Linux and 64-bit Windows. It measures an instrumented
fixture independently of the two application runs. It records file length,
OS allocation evidence, exact bytes returned through FileHandle, ZIP64 end
records and reads crossing both logical and physical 4 GiB when present.
Sparse or unknown allocation suppresses the throughput field. It compares a full scan,
64 deterministic random reads, a 64 KiB crossing and simultaneous requests
against independent file reads. Over-budget, out-of-range and post-close reads
must fail. A separate process intentionally abandons a reader. External tests
check Linux file descriptors and Windows exclusive-open results before,
during and after use. First and repeat launches include loader and shutdown.
There is no assertion of a physically cold disk. Throughput includes SHA-256
verification and bounded copies. Provide only real, fully written data for
performance measurements.

## Install, upgrade and roll back offline

Use the Ubuntu-built Installer from [the developer guide](../../docs/development/installer.md).
The producer accepts a local cache with the original Salt 3006.23 and 3008.6
archives under `salt-VERSION/`. Linux also needs the matching public
CPython 3.8.20 install_only archive from the 20240909 release. The app pins
its digest and checks the actual destination's case sensitivity and relative
links. Windows uses the Python included with Salt. The two overlay TARs
contain only a release marker.

```sh
python3 -B scripts/offline_setup.py out/installer/qaplet-one.com out/offline \
  --platform linux-x64 --salt .cache/sources \
  --python .cache/sources/cpython-3.8.20+20240909-x86_64-unknown-linux-gnu-install_only.tar.gz
cd out/offline
bash ./setup.com install box
printf 'theme=night\n' > box/config/local.txt
bash ./setup.com upgrade box
bash ./setup.com health box
bash ./setup.com rollback box
bash ./setup.com health box
cat box/config/local.txt
```

For Windows use `--platform win32-x64`, omit `--python`, then run
`.\setup.com` in a private directory beside its matching `assets.qap`.
Verify both before use. The journal selects all components in a version
slot together. The active version returns to 3006.23 and the local setting
remains `theme=night`. Health checks inspect files. They never start Salt.
Use a new destination and retain both version trees for rollback.
