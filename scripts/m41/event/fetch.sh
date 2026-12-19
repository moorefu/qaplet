#!/usr/bin/env bash
# Explicit optional online step. Build always rechecks the archives offline.
set -euo pipefail
src=$(realpath "$(dirname "$0")")
mkdir -p "$1"
cd "$1"
get_source() {
  if ! test -f "$1"; then
    curl -fSL --proto '=https' --proto-redir '=https' --max-time 90 "$2" -o "$1"
  fi
}
get_source libevent-release-2.1.12-stable.tar.gz https://codeload.github.com/libevent/libevent/tar.gz/refs/tags/release-2.1.12-stable
get_source libuv-v1.51.0.tar.gz https://dist.libuv.org/dist/v1.51.0/libuv-v1.51.0.tar.gz
sha256sum -c "$src/SHA256SUMS"
