#!/bin/busybox sh
# SPDX-License-Identifier: MIT
set -eu

root=/tmp/m3-platform
if test "$1" = setup; then
    /bin/busybox mkdir -p "$root"
    /bin/busybox mount -t tmpfs -o size=112m tmpfs "$root"
    /bin/busybox mkdir -p "$root/python" "$root/apps"
    (/bin/busybox free && cd "$root/python" && /bin/busybox tar -xzf /payload/platform/python.tar.gz) >setup-python.log 2>&1 || {
        /bin/busybox cat setup-python.log >&2
        exit 1
    }
    (cd "$root/apps" && /bin/busybox tar -xzf /payload/platform/apps.tar.gz) >setup-apps.log 2>&1 || {
        /bin/busybox cat setup-apps.log >&2
        exit 1
    }
    printf 'M3 guest test tools staged\n'
    exit 0
fi
case "$TMPDIR" in
    /tmp/command-m3-*) /bin/busybox mount -t tmpfs -o size=64m tmpfs "$TMPDIR" ;;
    *) exit 125 ;;
esac
cd "$TMPDIR"
ulimit -c 0
export PYTHONHOME="$root/python"
export LD_LIBRARY_PATH="$root/python/lib/aarch64-linux-gnu:/payload/oracle-libs"
unset NODE_OPTIONS NODE_PATH NODE_EXTRA_CA_CERTS NODE_ICU_DATA
status=0
"$root/python/bin/python3.12" -B -S -X utf8 /payload/test-tools/m3-guest-node-platform.py "$@" </dev/null || status=$?
cd /tmp
/bin/busybox umount "$TMPDIR"
/bin/busybox rmdir "$TMPDIR"
exit "$status"
