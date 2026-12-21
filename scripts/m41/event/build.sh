#!/usr/bin/env bash
# Offline producer. Arguments: repository cache root, new output directory.
set -euo pipefail
src=$(realpath "$(dirname "$0")")
cache=$(realpath "$1")
repo=$(realpath "${3:-$src/../../..}")
mkdir "$2"
out=$(realpath "$2")
mkdir -p "$out"/{bin,windows-only,lib/.aarch64}
cd "$(mktemp -d /var/tmp/m41-event-build.XXXXXX)"
export TMPDIR=$PWD PYTHONDONTWRITEBYTECODE=1
exec > "$out/build.log" 2>&1
echo "$PWD"
uname -a
cat /etc/os-release
(cd "$src"; sha256sum *) > "$out/source.sha256"
source "$src/../toolchain.sh"
export PATH=$tree/bin:$PATH
cosmocc --version
cosmoar --version
sha256sum "$tree"/bin/{cosmocc,cosmoar,ape-*.elf}
while read -r hash name; do
  cp "$cache/sources/m41-event/$name" .
done < "$src/SHA256SUMS"
sha256sum -c "$src/SHA256SUMS"
for file in *.tar.gz; do tar xf "$file"; done
patch --batch --fuzz=0 -p1 < "$src/port.patch"
set -x
source "$src/compile.sh"

set +x
for lib in libevent_core.a libuv.a; do
  for prefix in '' .aarch64/; do
    ar t "$prefix$lib" > "$out/lib/$prefix$lib.members"
    cp "$prefix$lib" "$out/lib/$prefix"
    nm -g "$prefix$lib" | awk '$1=="U"{u[$2]=1} NF==3{d[$3]=1}
      END{for(i in u) if(!d[i])print i}' | sort > "$out/lib/$prefix$lib.external"
  done
done
set -x
source "$src/link.sh"
cosmocc -D_COSMO_SOURCE -Os -Wl,--gc-sections "$src/iocp.c" -o iocp.exe
set +x
cp -r config "$out/"
cp {minimal,raw,event,uv_poll,uv_tcp}.exe "$out/bin"
cp iocp.exe "$out/windows-only"
for dir in bin windows-only; do
  (cd "$out/$dir"; sha256sum *.exe > sha256)
done
(cd "$out/lib"; sha256sum *.a .aarch64/*.a > sha256)
stat -c '%n %s' *.exe *.a .aarch64/*.a > "$out/sizes.txt"
for file in *.exe; do
  echo "$file"
  for elf in "$file.com.dbg" "$file.aarch64.elf"; do
    readelf -h "$elf" | grep Machine
    readelf -d "$elf"
    nm "$elf" | grep -E ' (poll|pollops|uv__io_poll|uv_poll_start|uv_tcp_connect|event_base_dispatch|uv__work_done|uv__signal_global_once_init|CreateIoCompletionPort|GetQueuedCompletionStatus|WSARecv)$' || true
  done
done > "$out/linkage.log"
bash "$src/notices.sh" > "$out/NOTICE"
python3 "$src/linux.py" "$out/bin" "$tree/bin/ape-x86_64.elf" > "$out/linux.log" 2>&1
if [[ ${GUEST:-} ]]; then
  bash "$src/guest.sh" "$out/bin" "$tree/bin" "$GUEST" > "$out/qemu.log" 2>&1
fi
echo PASS
