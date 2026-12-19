#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Ubuntu producer. Supply a fresh output directory and the shared .cache.
set -eu
src=$(cd "$(dirname "$0")" && pwd)
repo=$(realpath "$src/../../..")
cache=$(realpath "$2")
mkdir "$1"
out=$(realpath "$1")
export TMPDIR="$out"
source "$repo/scripts/m41/toolchain.sh"
cd "$out"
"$tree/bin/cosmocc" -Os -Wall -Wextra -Werror -I"$repo/src" -o probe.com "$src/probe.c"
"$tree/bin/cosmocc" -Os -Wall -DM41_BOUNDED -I"$repo/src" -o bounded.com "$repo/scripts/m41/reactor.c"
sha256sum probe.com bounded.com | tee binaries.sha256
