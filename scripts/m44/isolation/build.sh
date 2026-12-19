#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Link only the consumer against the supplied ABI 1 SDK.
set -euo pipefail
source /etc/os-release
test "$ID" = ubuntu
here=$(realpath "$(dirname "$0")")
cache=$(realpath "${1:?shared cache}")
sdk=$(realpath "${2:?unpacked sdk directory}")
mkdir "${3:?new output directory}"
cd "$3"
export TMPDIR=$PWD
pin=5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69
tc="$cache/toolchains/cosmocc"
bin="$tc/official-assimilate-linux-x86_64-v1/$pin/tree/bin"
echo "$pin  $tc/$pin/archive.zip" | sha256sum -c -
cmp "$tc/$pin/tree/bin/cosmocc" "$bin/cosmocc"
cmp "$tc/$pin/tree/bin/ape-x86_64.elf" "$bin/ape-x86_64.elf"
python3 -B - "$sdk" "$pin" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

sdk = Path(sys.argv[1])
manifest = json.loads((sdk / 'manifest.json').read_text())
if manifest['abi_version'] != 1 or manifest['toolchain_archive']['sha256'] != sys.argv[2]:
    raise SystemExit('incompatible SDK or toolchain')
files = {row['file']: row['sha256'] for row in manifest['components']}
for name in ('include/qaplet.h', 'lib/libqaplet.a', 'lib/.aarch64/libqaplet.a'):
    if hashlib.sha256((sdk / name).read_bytes()).hexdigest() != files['sdk/' + name]:
        raise SystemExit('SDK digest mismatch: ' + name)
print('SDK source', manifest['source_commit'])
PY
sha256sum "$here"/{isolation.c,owners.mjs,build.sh} "$here/../../../tests/fixtures/node-buffer/heap.mjs" \
  "$sdk"/{manifest.json,include/qaplet.h,lib/libqaplet.a,lib/.aarch64/libqaplet.a} > inputs.sha256
"$bin/cosmocc" -Os -Wall -Werror -I"$sdk/include" "$here/isolation.c" \
  "$sdk/lib/libqaplet.a" -Wl,--wrap=JS_ExecutePendingJob -lpthread -lm -o isolation.com
sha256sum -c inputs.sha256
sha256sum isolation.com
