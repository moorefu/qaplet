#!/usr/bin/env bash
set -euo pipefail
out=$(realpath "${1:?result directory}")
inputs=$(realpath "${2:?guest input directory}")
work=$(cat "$out/raw/build-dir")
src=$(cd "$(dirname "$0")" && pwd)
exec > >(tee "$out/raw/arm64.log") 2>&1
(cd "$work"; sha256sum -c "$src/tree.sha256")
(cd "$inputs"; sha256sum -c - <<'EOF'
75159df987469ba9feb93a638a7f2a42511802fbf0f06ff891d2702bd7d3b23c  linux-image-6.8.0-147-generic_6.8.0-147.147_arm64.deb
04c0407bb74306c4935bc843b66f3a2ea2cd00ed3463a0803741fb54c291bb72  preflight-initramfs.cpio.gz
EOF
)
export TMPDIR=$(mktemp -d /var/tmp/m41-others.arm.XXXXXXXX)
echo "$TMPDIR"
dpkg-deb -x "$inputs/linux-image-6.8.0-147-generic_6.8.0-147.147_arm64.deb" "$TMPDIR/generic"
kernel=$TMPDIR/Image
gzip -dc "$TMPDIR/generic/boot/vmlinuz-6.8.0-147-generic" > "$kernel"
mkdir "$TMPDIR/root"
cd "$TMPDIR/root"
gzip -dc "$inputs/preflight-initramfs.cpio.gz" | cpio -id --no-absolute-filenames 'bin/*' 'usr/*' 'lib/*'
mkdir -p proc sys dev tmp etc
cp "$work/tc/bin/ape-aarch64.elf" "$out/bin/"*.com "$out/raw/apes.sha256" .
sha256sum -c apes.sha256
chmod 555 *.com ape-aarch64.elf
cat > init <<'INIT'
#!/bin/sh
export PATH=/bin:/usr/bin
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
exec </dev/console >/dev/console 2>&1
ip link set lo up
uname -a
getconf PAGESIZE
run() {
  sha256sum -c apes.sha256 || return 1
  for f in minimal.com poll.com libev.com cares.com both.com; do
    echo "$f"
    ./ape-aarch64.elf "./$f" || return 1
    echo "exit=0"
  done
  sha256sum -c apes.sha256
}
run && echo M41_ARM_PASS
poweroff -f
INIT
chmod 755 init
find . -print0 | cpio -o --null -H newc > ../boot.cpio
qemu-system-aarch64 --version
timeout 60 qemu-system-aarch64 -machine virt-6.2,gic-version=3 -cpu cortex-a72 \
  -accel tcg,thread=single -smp 1 -m 640M -display none -serial stdio -monitor none \
  -nic none -no-reboot -kernel "$kernel" -initrd ../boot.cpio \
  -append 'console=ttyAMA0 rdinit=/init panic=-1 quiet' | tee ../serial.log
grep -q '^M41_ARM_PASS' ../serial.log
grep -q "^4096[[:space:]]*$" ../serial.log
