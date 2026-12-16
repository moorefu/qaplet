# SPDX-License-Identifier: MIT
"""The preview extends C9 coverage without changing the three historical targets."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class DarwinPreview(unittest.TestCase):
    def test_darwin_supplement_uses_the_same_native_job_and_supply(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import m3_ci
        jobs = json.loads((ROOT / ".github/workflows/m3-acceptance.yml").read_bytes())["jobs"]
        native = jobs["native"]
        steps = native["steps"]
        supplement, = [s for s in steps if "--lane m2-darwin-c9 " in s.get("run", "")]
        original, = [s for s in steps if "--lane m2-c9 " in s.get("run", "")]
        self.assertEqual(supplement["run"], original["run"].replace("m2-c9", "m2-darwin-c9"))
        self.assertEqual(supplement["if"], "${{ !cancelled() && steps.download-supply.outcome == 'success' && "
                         "(matrix.target == 'darwin-x64' || matrix.target == 'darwin-arm64') }}")
        self.assertNotIn("continue-on-error", supplement)
        self.assertEqual(m3_ci.CYCLE_TARGETS, ("linux-x64", "linux-arm64", "win-x64"))
        self.assertEqual(m3_ci.DARWIN_CYCLE_TARGETS, ("darwin-x64", "darwin-arm64"))
        self.assertEqual(set(m3_ci.CYCLE_TARGETS + m3_ci.DARWIN_CYCLE_TARGETS),
                         {row["target"] for row in native["strategy"]["matrix"]["include"]})

    def test_darwin_requires_both_original_host_probes_and_current_supply(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import evidence_m3_legacy_continuity as continuity
        with tempfile.TemporaryDirectory() as temp:
            checkout = Path(temp)
            (checkout / "compat").mkdir()
            for version in ("0.1.0", "0.1.0-alpha.1"):
                (checkout / "compat/matrix.json").write_text(json.dumps({"identity": {"version": version}}), encoding="utf-8")
                self.assertEqual(continuity.cycle_scope("linux-x64", checkout), "m2-c9")
                for target in ("darwin-x64", "darwin-arm64"):
                    self.assertEqual(continuity.cycle_scope(target, checkout),
                                     "m2-darwin-c9" if version.endswith("alpha.1") else None)
            lane = {"host": {"translation": {}}, "commands": []}
            child = {"commands": []}
            with self.assertRaisesRegex(ValueError, "Darwin native architecture"):
                continuity.verify_darwin_host(None, lane, child, "/repo", "/result", "darwin-arm64", raw="/raw")

    def test_darwin_requires_ordered_raw_probes_in_parent_and_child(self):
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from evidence_m3_legacy_continuity import verify_darwin_host
        from types import SimpleNamespace
        from copy import deepcopy
        keys = ("sysctl.proc_translated", "hw.optional.arm64")
        for target in ("darwin-x64", "darwin-arm64"):
            data = {}
            translation = {}
            outer, inner = [], []
            for i, key in enumerate(keys):
                if target == "darwin-arm64":
                    result = dict(exit_code=0, stdout=f"{i}\n", stderr="")
                else:
                    result = dict(exit_code=1, stdout="", stderr=f"sysctl: unknown oid '{key}'\n")
                translation[key] = result
                for commands, root in ((outer, "/outer"), (inner, "/inner")):
                    record = dict(argv=["/usr/sbin/sysctl", "-n", key], cwd="/repo", timed_out=False,
                                  exit_code=result["exit_code"])
                    for stream in ("stdout", "stderr"):
                        path = f"{root}/{key}.{stream}.log"
                        record[stream + "_log"] = path
                        data[path] = result[stream].encode()
                    commands.append(record)
            lane = {"host": {"translation": translation}, "commands": outer}
            child = {"commands": [*inner, {"argv": ["cycles"]}]}

            def verify(parent, incoming):
                return verify_darwin_host(SimpleNamespace(read=data.__getitem__), parent, incoming,
                                          "/repo", "/outer", target, raw="/inner")

            self.assertEqual(verify(lane, child), inner)
            for role in ("lane", "child"):
                for mistake in ("missing", "reordered", "log"):
                    with self.subTest(target=target, role=role, mistake=mistake):
                        parent, incoming = deepcopy(lane), deepcopy(child)
                        commands = (parent if role == "lane" else incoming)["commands"]
                        original = data.copy()
                        if mistake == "missing":
                            del commands[0]
                        elif mistake == "reordered":
                            commands[0], commands[1] = commands[1], commands[0]
                        else:
                            data[commands[1]["stdout_log"]] += b"extra"
                        with self.assertRaises(ValueError):
                            verify(parent, incoming)
                        data = original
