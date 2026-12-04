#!/bin/busybox sh
# SPDX-License-Identifier: MIT
set -eu

# PID 1 gives each command a private RAM-backed directory.
cd "$TMPDIR"
unset NODE_OPTIONS NODE_PATH NODE_EXTRA_CA_CERTS NODE_ICU_DATA
case "$1" in
    example)
        shift
        printf 'input\000\303\251\377\n' > stdin.bin
        "$@" <stdin.bin >capture.stdout 2>capture.stderr || exit $?
        printf 'M3G 1\n'
        for name in capture.stdout capture.stderr host.jsonl instance-open.json instance-closed.json; do
            if test -f "$name"; then
                printf '%s ' "$name"
                /bin/busybox base64 "$name" | /bin/busybox tr -d '\n'
                printf '\n'
            fi
        done
        ;;
    mixed)
        shift
        "$@" </dev/null >capture.stdout 2>capture.stderr || exit $?
        printf 'M3G 1\n'
        for name in capture.stdout capture.stderr owner.log output.bin; do
            if test -f "$name"; then
                printf '%s ' "$name"
                /bin/busybox base64 "$name" | /bin/busybox tr -d '\n'
                printf '\n'
            fi
        done
        ;;
    endurance)
        shift
        /bin/busybox cp /payload/endurance/input.bin input.bin
        status=0
        "$@" </dev/null >capture.stdout 2>capture.stderr || status=$?
        printf 'M3G 1\n'
        for name in capture.stdout capture.stderr progress.ndjson barriers.ndjson; do
            if test -f "$name"; then
                printf '%s ' "$name"
                /bin/busybox base64 "$name" | /bin/busybox tr -d '\n'
                printf '\n'
            fi
        done
        exit "$status"
        ;;
    exec)
        shift
        exec "$@" </dev/null
        ;;
    *) exit 125 ;;
esac
