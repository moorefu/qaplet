#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Usage: bash build.sh CHECKOUT SHARED_CACHE OUTPUT
set -euo pipefail
src=$(realpath "$(dirname "$0")")
repo=$(realpath "${1:?checkout}")
cache=$(realpath "${2:?cache}")
mkdir -p "${3:?output}"
out=$(realpath "$3")
pin=5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69
tc=$cache/toolchains/cosmocc/$pin
bin=$cache/toolchains/cosmocc/official-assimilate-linux-x86_64-v1/$pin/tree/bin
export TMPDIR
TMPDIR=$(mktemp -d /var/tmp/m41-native.XXXXXXXX)
cd "$TMPDIR"
set -x
pwd
. /etc/os-release
test "$ID" = ubuntu
uname -srmo
echo "$pin  $tc/archive.zip" | sha256sum -c -
cmp "$tc/tree/bin/cosmocc" "$bin/cosmocc"
cmp "$tc/tree/bin/ape-x86_64.elf" "$bin/ape-x86_64.elf"
"$bin/cosmocc" --version
sha256sum "$src/r3.c" "$repo/src/tcp_transport."{c,h} "$repo/include/qaplet.h" \
  "$bin/cosmocc" "$bin/ape-x86_64.elf" > "$out/inputs.sha256"
"$bin/cosmocc" -O2 -std=gnu11 -Wall -Wextra -Werror -I"$repo/src" -I"$repo/include" \
  "$src/r3.c" "$repo/src/tcp_transport.c" -o r3.exe
sha256sum -c "$out/inputs.sha256"
cp r3.exe "$out/r3.exe"
cd "$out"
sha256sum r3.exe > binary.sha256
timeout 60s "$bin/ape-x86_64.elf" ./r3.exe > ubuntu.csv
sha256sum -c binary.sha256
sha256sum ubuntu.csv > ubuntu.sha256
