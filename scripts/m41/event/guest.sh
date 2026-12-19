#!/usr/bin/env bash
# Usage: guest.sh bin-dir toolchain-bin unpacked-guest-dir
set -euo pipefail
bin=$(realpath "$1")
tools=$(realpath "$2")
guest=$(realpath "$3")
cd "$(mktemp -d /var/tmp/m41-event-guest.XXXXXX)"
qemu-system-aarch64 --version
mkdir -p root/{dev,proc,bin,tmp}
cp "$guest"/busybox-static_*/usr/bin/busybox root/bin/
echo '52151e7f322f926b64049cdaa1410dc3ea6485525e0624b05813791c219ae933  root/bin/busybox' | sha256sum -c
cp "$tools/ape-aarch64.elf" root/ape
case "${4:-libs}" in
  libs) cp "$bin"/*.exe "$bin/sha256" root/ ;;
  readiness)
    for f in reactor reactor-bounded epoll; do cp "$bin/$f.com" "root/$f.exe"; done
    # Bind the renamed files to the producer. Never derive expectations
    # from the guest staging directory or accept arbitrary manifest paths.
    mapfile -t sums < "$bin/readiness.sha256"
    test "${#sums[@]}" = 3
    i=0
    for f in reactor reactor-bounded epoll; do
      line=${sums[i++]}
      digest=${line%% *}
      [[ $digest =~ ^[a-f0-9]{64}$ && $line == "$digest  $f.com" ]] || exit 1
      printf '%s  %s.exe\n' "$digest" "$f" >>root/sha256
    done
    (cd root; sha256sum -c sha256)
    ;;
  *) exit 2 ;;
esac
sha256sum "$guest/Image" root/ape
ln -s busybox root/bin/sh
cat > root/init <<'INIT'
#!/bin/sh
export PATH=/bin
busybox mount -t devtmpfs devtmpfs /dev
busybox mount -t proc proc /proc
busybox uname -a
busybox ip link set lo up
busybox ip addr show lo
if busybox sha256sum -c sha256; then
  for f in *.exe; do
    echo "begin $f"
    case "$f" in
      epoll.exe) busybox timeout 8 /ape "/$f" 64 3 epoll ;;
      reactor.exe) busybox timeout 8 /ape "/$f" 64 3 ae ;;
      reactor-bounded.exe) busybox timeout 8 /ape "/$f" 64 3 poll ;;
      *) busybox timeout 6 /ape "/$f" ;;
    esac
    echo "exit $f $?"
  done
  busybox sha256sum -c sha256 && echo END-VERIFIED
fi
busybox poweroff -f
INIT
chmod +x root/init root/ape root/bin/busybox
(cd root; find . | cpio -o -H newc) > initrd
timeout 50 qemu-system-aarch64 -machine virt-6.2,gic-version=3 -accel tcg \
  -cpu cortex-a72 -m 768 -smp 2 -nic none -nographic -no-reboot -monitor none \
  -kernel "$guest/Image" -initrd initrd -append 'console=ttyAMA0 rdinit=/init quiet panic=1' | tee serial
grep -q END-VERIFIED serial
if [[ ${4:-libs} == readiness ]]; then
  for f in reactor reactor-bounded epoll; do grep -q "exit $f.exe 0" serial; done
else
  for f in minimal raw event uv_poll uv_tcp; do grep -q "exit $f.exe 0" serial; done
  test "$(grep -c 'PASS rounds=3' serial)" = 4
fi
