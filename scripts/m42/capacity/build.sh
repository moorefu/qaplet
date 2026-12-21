#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# bash build.sh SOURCE_ROOT COSMOCC_BIN NEW_OUTPUT REVISION
set -euo pipefail
[[ $(uname -sm) = "Linux x86_64" ]]
grep -qx 'VERSION_ID="22.04"' /etc/os-release
here=$(realpath "$(dirname "$0")")
repo=$(realpath "$1")
bin=$(realpath "$2")
mkdir "$3"
cd "$3"
export TMPDIR=$PWD HOME=$PWD XDG_CACHE_HOME=$PWD
{
  uname -a
  getconf PAGESIZE
  ulimit -n
  echo "$4"
  sha256sum "$bin/cosmocc" "$here/capacity.c" "$here/build.sh"
} | tee context.txt
for file in net_socket.c net_socket.h tcp_transport.c net_wait.h net_backend.h; do
  cp "$repo/src/$file" .
done
sha256sum net_socket.* tcp_transport.c net_wait.h net_backend.h > sources.sha256
grep -qx '#define QAPLET_NET_MAX 64' net_socket.h
sed -n '/^struct pollfd qaplet_tcp_watch(/,/^}/p' tcp_transport.c > watch.inc
sed -n '/^static short interest(stream \*s) {/,/^\/\* Manual pumps/{ /^\/\* Manual pumps/!p; }' net_socket.c > sleep.inc
grep -q '^int qaplet_net_sleep_locked(' sleep.inc
grep -q '^struct pollfd qaplet_tcp_watch(' watch.inc
# Isolate extrapolation above the runtime limit from the stock-size probe.
for limit in 64 4096; do
  "$bin/cosmocc" -Os -Wall -I. -DQAPLET_NET_MAX=$limit "$here/capacity.c" -o "wait-$limit.com"
done
sha256sum wait-*.com watch.inc sleep.inc | tee probe.sha256
