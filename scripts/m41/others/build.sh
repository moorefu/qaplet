#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
cache=$(realpath "${1:?cache root}")
out=$(realpath -m "${2:?result directory}")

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
# Optional reuse of a previously verified Ubuntu extraction, kept read-only.
if [[ -n ${M41_TC:-} ]]; then
  ln -s "$(realpath "$M41_TC")" tc
else
  unzip -q "$cache/downloads/m31-5.1.0/asset-880037446.zip" -d tc
fi
sha256sum -c "$src/tree.sha256"
cp libev-4.33/LICENSE "$out/licenses/libev-4.33.txt"
cp c-ares-1.34.6/LICENSE.md "$out/licenses/c-ares-1.34.6.md"
cp "$src"/{libs.mk,probes.mk,ares_config.h,probe.c,minimal.c} .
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
cp *.com "$out/bin/"
sha256sum *.com > "$out/raw/apes.sha256"
wc -c *.com | tee "$out/raw/sizes.txt"
(cd "$out/bin"; sha256sum -c "$out/raw/apes.sha256")

# Matched Windows instrumentation build. One raw byte per checkpoint.
mkdir -p "$out/read-test"/{bin,raw}
sed -i 's/    CHECK(getchar() ==/    char byte;\n    CHECK(read(0, \&byte, 1) == 1 \&\& byte ==/' probe.c
grep -F 'CHECK(read(0,' probe.c
make -j4 -f probes.mk probes > "$out/read-test/raw/link.log"
cp *.com "$out/read-test/bin/"
sha256sum *.com > "$out/read-test/raw/apes.sha256"
