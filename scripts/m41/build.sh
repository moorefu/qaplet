#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -eu
src=$(cd "$(dirname "$0")" && pwd)
repo=$(realpath "$src/../..")
cache=$(realpath "${2:-$repo/.cache}")
mkdir "$1"
out=$(realpath "$1")
source "$src/toolchain.sh"
cd "$out"
export TMPDIR="$out"
for name in reactor iocp split; do
  "$tree/bin/cosmocc" -Os -Wall -o "$name.com" "$src/$name.c"
done
"$tree/bin/cosmocc" -Os -DEPOLL_LT -o epoll.com "$src/reactor.c"
for name in reactor split; do
  "$tree/bin/cosmocc" -Os -Wall -DM41_BOUNDED -I"$src/../../src" -o "$name-bounded.com" "$src/$name.c"
done
sha256sum *-bounded.com reactor.com iocp.com split.com epoll.com
