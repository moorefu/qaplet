#!/usr/bin/env bash
set -euo pipefail
out=$(realpath "${1:?result directory}")
work=$(cat "$out/raw/build-dir")
src=$(cd "$(dirname "$0")" && pwd)
exec > >(tee "$out/raw/linux.log") 2>&1
(cd "$work"; sha256sum -c "$src/tree.sha256")
loader=$work/tc/bin/ape-x86_64.elf
cd "$out/bin"
uname -a
sha256sum -c "$out/raw/apes.sha256"
for f in minimal.com poll.com libev.com cares.com both.com; do
  echo "$f"
  timeout 6 "$loader" "./$f"
  echo "exit=$?"
done
timeout 6 strace -f -o "$out/raw/both.strace" -e trace=%network,%process,openat,close,poll,ppoll "$loader" ./both.com
sha256sum -c "$out/raw/apes.sha256"
