# SPDX-License-Identifier: MIT
# Sourced by both Ubuntu producers. No PATH fallback for the compiler.
export PYTHONDONTWRITEBYTECODE=1
digest=5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69
# Verify in place. Do not copy or re-extract the toolchain on the WSL volume.
original=$(python3 "$repo/scripts/nightly_toolchain.py" path \
  --cache-dir "$cache/toolchains/cosmocc" --report "$out/toolchain.json")
test "$original" = "$cache/toolchains/cosmocc/$digest/tree"
tree=$original
# WSL Interop may route MZ compiler helpers through Windows. Use the
# repository's pre-existing Linux ELF view and validate it without writes.
if [[ -d "$cache/toolchains/cosmocc/official-assimilate-linux-x86_64-v1/$digest/tree" ]]; then
  tree=$(python3 - "$repo" "$original" <<'PY'
import json, sys
from pathlib import Path
repo, original = map(Path, sys.argv[1:])
sys.path.insert(0, str(repo / "scripts"))
from native_toolchain import RECIPE, check_view, plan_view
lock = json.loads((repo / "toolchains/cosmocc.lock.json").read_text())
view = original.parents[1] / RECIPE / lock["archive"]["sha256"] / "tree"
check_view(view, original, *plan_view(original, lock))
print(view)
PY
)
fi
