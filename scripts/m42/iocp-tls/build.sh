#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Ubuntu producer. Use an existing m4_provider.build directory or build offline.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
repo=$(realpath "$1")
cache=$(realpath "$2")
mkdir "$3"
out=$(realpath "$3")
provider=$(realpath "${4:-$out}")
export TMPDIR="$out" PYTHONDONTWRITEBYTECODE=1
cd "$out"
source "$repo/scripts/m41/toolchain.sh"
PYTHONPATH="$repo/scripts" python3 - "$provider" "$cache" "$tree" <<'PY'
from pathlib import Path
import sys
import m4_provider, m4_tls_test
provider, cache, tree = map(Path, sys.argv[1:])
if provider == Path.cwd():
    m4_provider.build(provider, cache, tree)
m4_tls_test.credentials(Path.cwd())
PY
u="$provider/upstream/mbedtls-4.1.2"
libs=("$provider"/lib/library/libmbed{tls,x509}.a "$provider"/lib/tf-psa-crypto/core/libtfpsacrypto.a)
for lib in "${libs[@]}"; do
    sha256sum "$lib" "$(dirname "$lib")/.aarch64/$(basename "$lib")"
done >provider.sha256
"$tree/bin/cosmocc" -Os -Wall -Wextra -Werror -DMBEDTLS_THREADING_C \
    -DMBEDTLS_THREADING_PTHREAD -DQAPLET_PSA_PROVIDER -I"$repo/src" \
    -I"$repo/scripts/m42/iocp" -I"$u/include" -I"$u/tf-psa-crypto/include" \
    -I"$u/tf-psa-crypto/drivers/builtin/include" "$here/tls.c" "${libs[@]}" \
    -lm -lpthread -o tls.com
sha256sum tls.com | tee binaries.sha256
