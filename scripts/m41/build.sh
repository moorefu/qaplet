#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu
src=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
cd "$1"
for name in reactor iocp split; do
  "${COSMOCC:-cosmocc}" -Os -Wall -o "$name.com" "$src/$name.c"
done
"${COSMOCC:-cosmocc}" -Os -DEPOLL_LT -o epoll.com "$src/reactor.c"
for name in reactor split; do
  "${COSMOCC:-cosmocc}" -Os -Wall -DM41_BOUNDED -I"$src/../../src" -o "$name-bounded.com" "$src/$name.c"
done
sha256sum *-bounded.com reactor.com iocp.com split.com epoll.com
