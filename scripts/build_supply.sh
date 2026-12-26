#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Only the disconnected and unprivileged worker invokes this recipe.
set -euo pipefail
test "$(id -u)" != 0
python scripts/build_ape.py prepare-toolchain --report $SUPPLY/inputs/native-toolchain.json
if [ "$WINDOWS_ONLY" = true ]; then
    python scripts/verification_public_c.py --supply "$SUPPLY" build --plan out/verification/plan.json
    exit
fi
make build-ape OUT=$SUPPLY/core APE_OUTPUT_DIR=$SUPPLY/core/artifacts &
first=$!
python scripts/sdk.py build --output-dir $SUPPLY/sdk/artifacts --report $SUPPLY/sdk/build.json &
second=$!
wait "$first"
wait "$second"
if [ "$HOST_PROBES" = true ]; then
    python scripts/m2_waker.py build --output-dir $SUPPLY/m2-probes/waker/artifacts --report $SUPPLY/m2-probes/waker/build-info.json &
    first=$!
    python scripts/m2_stdio.py build --output-dir $SUPPLY/m2-probes/stdio/artifacts --report $SUPPLY/m2-probes/stdio/build-info.json &
    second=$!
    wait "$first"
    wait "$second"
    python scripts/m2_process.py build --output-dir $SUPPLY/m2-probes/process/artifacts --report $SUPPLY/m2-probes/process/build-info.json
fi
if [ "$NATIVE_PROBES" = true ]; then
    python scripts/native_io.py build --output-dir $SUPPLY/io/artifacts --report $SUPPLY/io/build-info.json &
    first=$!
    python scripts/m2_tty.py build --output-dir $SUPPLY/m2-probes/tty/artifacts --report $SUPPLY/m2-probes/tty/build-info.json &
    second=$!
    wait "$first"
    wait "$second"
fi
if [ "$DARWIN" = true ]; then
    python scripts/startup_loaders.py build --producer-report $SUPPLY/core/build-info.json --output-dir $SUPPLY/loaders --report $SUPPLY/loaders/helpers.json
fi
if [ "$PAGE_PROBE" = true ]; then
    python scripts/pages64k.py build --output-dir $SUPPLY/pages64k/artifacts --report $SUPPLY/pages64k/build-info.json
fi
if [ "$CLI_CLIENTS" = true ]; then
    python scripts/sdk.py cli-consume --build-only --build-report "$SUPPLY/sdk/build.json" --artifact "$SUPPLY/sdk/artifacts/qaplet-host.com" --output-dir "$SUPPLY/cli-contract/artifacts" --report "$SUPPLY/cli-contract/build.json"
fi
if [ "$PAGE_PROBE" = true ]; then
    python scripts/sdk_guest_cli.py build --toolchain-cache .cache/toolchains/cosmocc --helper-source-cache .cache/sources/ape-loader --build-dir .cache/build --output-dir "$SUPPLY/cli/artifacts" --report "$SUPPLY/cli/build-info.json"
fi
python scripts/verification_public_c.py --supply $SUPPLY build --plan out/verification/plan.json
