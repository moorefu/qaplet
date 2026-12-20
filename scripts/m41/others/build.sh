#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
cache=$(realpath "${1:?cache root}")
out=$(realpath -m "${2:?result directory}")
baseline=$(realpath "${3:?Qaplet checkout}")
[[ $(. /etc/os-release; echo "$ID") == ubuntu ]]
mkdir -p "$out"/{bin,raw,licenses}
work=$(mktemp -d /var/tmp/m41-others.build.XXXXXXXX)
echo "$work" | tee "$out/raw/build-dir"
export TMPDIR="$work" LC_ALL=C
cd "$work"
exec > >(tee "$out/raw/build.log") 2>&1
uname -a
cat /etc/os-release
(cd "$cache"; sha256sum -c "$src/inputs.sha256")
tar xzf "$cache/sources/m41-others/libev-4.33.tar.gz"
tar xzf "$cache/sources/m41-others/c-ares-1.34.6.tar.gz"
# Use the pinned archive, excluding unused modes and C++/clang payloads.
# Convert only private tool copies so Linux never needs binfmt or WSL interop.
unzip -q "$cache/downloads/m31-5.1.0/asset-880037446.zip" -d tc \
  -x '*/lib/*/*' '*/lib/libcxx.a' '*/cc1plus' 'libexec/clang'
sha256sum -c "$src/tree.sha256"
while IFS= read -r -d '' tool; do
  if [[ $(head -c2 "$tool") == MZ ]]; then
    tc/bin/ape-x86_64.elf tc/bin/assimilate -exc "$tool"
    readelf -h "$tool" | grep -q 'Machine:.*X86-64'
    sha256sum "$tool"
  fi
done < <(find tc/bin tc/libexec -type f ! -name assimilate -print0)
cp libev-4.33/LICENSE "$out/licenses/libev-4.33.txt"
cp c-ares-1.34.6/LICENSE.md "$out/licenses/c-ares-1.34.6.md"
cp "$src"/{probes.mk,probe.c,libs.mk,ares_config.h,minimal.c} .
sha256sum *.mk *.c *.h
make -j8 -f probes.mk probes
sha256sum *.a .aarch64/*.a
for arch in x86_64 aarch64; do
  prefix=
  if [[ $arch == aarch64 ]]; then prefix=.aarch64/; fi
  for lib in libev.a libcares.a; do
    echo "$arch $lib"
    "tc/bin/$arch-linux-cosmo-ar" t "$prefix$lib" | wc -l
  done
done
python3 -B "$src/pack.py" "$baseline" "$cache" "$out"
sha256sum "$out/bin/ape-aarch64.elf"
cp *.com "$out/bin/"
sha256sum *.com > "$out/raw/apes.sha256"
wc -c *.com | tee "$out/raw/sizes.txt"
(cd "$out/bin"; sha256sum -c "$out/raw/apes.sha256")
