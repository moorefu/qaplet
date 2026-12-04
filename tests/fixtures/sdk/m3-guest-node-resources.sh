#!/bin/busybox sh
# SPDX-License-Identifier: MIT
set -eu

cd "$TMPDIR"
case "$1" in
    mixed)
        shift
        : >stdin.bin
        status=0
        "$@" <stdin.bin >capture.stdout 2>capture.stderr || status=$?
        printf 'M3G 1\n'
        for name in capture.stdout capture.stderr owner.log output.bin; do
            if test -f "$name"; then
                printf '%s ' "$name"
                /bin/busybox base64 "$name" | /bin/busybox tr -d '\n'
                printf '\n'
            fi
        done
        exit "$status"
        ;;
    *) exit 125 ;;
esac
