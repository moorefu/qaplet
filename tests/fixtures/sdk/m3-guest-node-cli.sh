#!/bin/busybox sh
# SPDX-License-Identifier: MIT
set -eu

cd "$TMPDIR"
unset NODE_OPTIONS NODE_PATH NODE_EXTRA_CA_CERTS NODE_ICU_DATA
if test "$1" = oracle; then
    shift
    export LD_LIBRARY_PATH=/payload/oracle-libs
fi
case "$1" in
    exec)
        shift
        : >stdin.bin
        exec "$@" <stdin.bin
        ;;
    sidecar)
        file=$2
        shift 2
        : >stdin.bin
        "$@" <stdin.bin
        /bin/busybox cat "$file"
        ;;
    readline)
        shift
        printf 'one\r\ntwo\rthree\nfour' >stdin.bin
        "$@" <stdin.bin
        /bin/busybox cat result.json
        ;;
    unsafe)
        shift
        printf 'input\000\303\251\377\n' >stdin.bin
        /bin/busybox mkfifo stdout.pipe stderr.pipe
        /bin/busybox cat stdout.pipe >capture.stdout & stdout_reader=$!
        /bin/busybox cat stderr.pipe >capture.stderr & stderr_reader=$!
        status=0
        "$@" <stdin.bin >stdout.pipe 2>stderr.pipe || status=$?
        wait "$stdout_reader"
        wait "$stderr_reader"
        printf 'M3G 1\n'
        for name in capture.stdout capture.stderr host.jsonl instance-closed.json; do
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
