# Run in extracted source root.
set -euo pipefail
echo 'libevent 2.1.12-stable and libuv 1.51.0, modified for the M4.1 poll experiments.'
echo 'See port.patch and compile.sh for modifications. Cosmopolitan retains its embedded notices.'
for file in libevent*/LICENSE libuv*/LICENSE{,-extra}; do
  echo "===== $file ====="
  cat "$file"
done
# Include additional source notices, deduplicated across upstream files.
python3 - <<'PY'
from pathlib import Path
import re
seen = set()
for folder in ("libevent-*/", "libuv-*/src/", "libuv-*/include/"):
    for root in Path(".").glob(folder):
        if not root.is_dir():
            continue
        files = root.glob("*.[ch]") if folder.startswith("libevent") else root.rglob("*.[ch]")
        if folder.startswith("libevent"):
            files = [*files, *root.glob("include/event2/*.h"), root / "compat/sys/queue.h"]
        for path in sorted(files):
            text = path.read_text(errors="replace")
            for comment in re.findall(r"/\*.*?\*/", text, re.S):
                if "copyright" in comment.lower() and comment not in seen:
                    print("=====", path, "=====")
                    print(comment)
                    seen.add(comment)
PY
