#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Ubuntu only. Consume existing M4.2 provider archives without rebuilding.
set -euo pipefail
source_dir=$(realpath "$(dirname "$0")")
repo=$(realpath "$source_dir/../../..")
cache=$(realpath "${1:?shared cache}")
provider=$(realpath "${2:?m4_provider build directory}")
mkdir "${3:?new output directory}"
out=$(realpath "$3")
source /etc/os-release
test "$ID" = ubuntu
export TMPDIR="$out"
cd "$out"
pin=5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69
tc="$cache/toolchains/cosmocc/$pin"
bin="$cache/toolchains/cosmocc/official-assimilate-linux-x86_64-v1/$pin/tree/bin"
# Same offline compiler checks as m41/native.
echo "$pin  $tc/archive.zip" | sha256sum -c -
cmp "$tc/tree/bin/cosmocc" "$bin/cosmocc"
cmp "$tc/tree/bin/ape-x86_64.elf" "$bin/ape-x86_64.elf"
u="$provider/upstream/mbedtls-4.1.2"
libs=("$provider"/lib/library/libmbed{tls,x509}.a "$provider/lib/tf-psa-crypto/core/libtfpsacrypto.a")
{
    sha256sum "$source_dir"/{build.sh,native.c} "$repo/src"/{tcp_transport.c,tcp_transport.h,tls_memory.h} \
        "$repo/include/qaplet.h" "$bin/cosmocc" "$bin/ape-x86_64.elf"
    for lib in "${libs[@]}"; do
        sha256sum "$lib" "$(dirname "$lib")/.aarch64/$(basename "$lib")"
    done
} > inputs.sha256
"$bin/cosmocc" -O2 -std=gnu11 -Wall -Wextra -Werror -DMBEDTLS_THREADING_C \
    -DMBEDTLS_THREADING_PTHREAD -DQAPLET_PSA_PROVIDER -I"$repo/src" -I"$repo/include" \
    -I"$u/include" -I"$u/tf-psa-crypto/include" -I"$u/tf-psa-crypto/drivers/builtin/include" \
    "$source_dir/native.c" "$repo/src/tcp_transport.c" "${libs[@]}" -lm -lpthread -o download.com
sha256sum -c inputs.sha256
sha256sum download.com | tee binary.sha256
