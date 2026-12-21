# SPDX-License-Identifier: MIT
"""Negative control with real children. Pass paths to repo, cache, tool and fresh output."""
import asyncio
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import run


invoke = run.invoke


def corrupt(cmd, work, timeout):
    result = invoke(cmd, work, timeout)
    assert result[0] == 0, result
    for line in result[1].splitlines():
        batch = json.loads(line)
        assert all("error" not in s for s in batch["samples"])
        path = work / batch["samples"][0]["file"]
        data = path.read_bytes()
        path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
    return result


async def check():
    repo, cache, tool, out = (Path(arg).resolve() for arg in sys.argv[1:])
    args = SimpleNamespace(repo=repo, cache=cache, tool=tool, out=out,
                           scratch=None if run.WINDOWS else Path("/var/tmp"),
                           layers=["file", "https-file"], sizes=[65536],
                           counts=[1, 2], warmup=0, repeats=1, timeout=10)
    with patch.object(run, "invoke", corrupt):
        assert await run.run(args) == 1
    rows = json.loads((out / "summary.json").read_text())
    assert len(rows) == 8
    for line in (out / "raw.jsonl").read_text().splitlines():
        raw = json.loads(line)
        assert raw["verified_files"] == 1 and raw["failed_counts"] == [1, 2]
        for batch in map(json.loads, raw["stdout"].splitlines()):
            n = batch["count"]
            row, = [r for r in rows if r["runtime"] == raw["runtime"] and
                    r["layer"] == raw["layer"] and r["count"] == n]
            assert row["ok"] == n - 1 and row["failed"] == 1
            assert row["errors"] == {"File mismatch": 1}
            assert row["latency_ms"] == run.distribution([s["ms"] for s in batch["samples"][1:]])
            rate = 1000 * (n - 1) / batch["elapsed"]
            assert row["sessions_s"] == rate and row["MiB_s"] == rate / 16
    print("PASS: one byte changed in the first file of every batch, only intact samples counted")


if __name__ == "__main__":
    asyncio.run(check())
