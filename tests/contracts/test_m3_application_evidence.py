"""App score selection through the native matrix CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "scripts/m3_native_matrix.py"
sys.path.insert(0, str(RUNNER.parent))

from input_lock import InputLock

COMMANDER = {
    "40-commander-transform": ["transform-pipes", "transform-files"],
    "40-commander-help-version": ["help", "version"],
    "40-commander-parse-errors": ["unknown", "missing-required", "missing-value"],
    "40-commander-file-errors": ["missing-file", "invalid-path", "missing-parent", "denied-destination"],
    "40-commander-original-imports": ["original-imports"],
}
CLACK = ["success", "long-wait", "decline", "escape", "raw-ctrl-c", "eof", "sigint", "sigterm", "save-error"]


class OriginalApplicationCatalogContract(unittest.TestCase):
    def test_catalog_routes_original_apps_to_all_native_backends(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            subprocess.run([sys.executable, "-B", str(RUNNER), "catalog", "--report", str(report)], check=True)
            catalog = json.loads(report.read_bytes())
        targets = [row["target"] for row in catalog["native"]]
        for case_id, variants in COMMANDER.items():
            self.assertEqual(catalog["cases"][case_id]["application_route"],
                             {"lane": "commander", "cases": dict.fromkeys(targets, variants)})
        self.assertEqual(catalog["cases"]["41-clack-app"]["application_route"], {
            "lane": "clack",
            "cases": {target: [case for case in CLACK if target != "win-x64" or case != "sigterm"]
                      for target in targets},
        })
        self.assertEqual(catalog["cases"]["41-clack-app"]["applicable"], targets)
        host, heap, legacy = (catalog["cases"][case_id] for case_id in
                              ("40-commander-host", "40-error-stack-heap", "40-error-stack-legacy"))
        for case in (host, heap, legacy):
            self.assertNotIn("application_route", case)
        self.assertEqual(host["c_route"], {"lane": "commander_host", "modes": ["missing", "budget", "budget-fit", "stop"]})
        self.assertEqual(heap["c_route"], {"lane": "commander_host", "modes": ["stack-fit", "stack-heap"],
                                           "kind": "controlled-engine-heap"})
        self.assertEqual(legacy["native_route"], {"lane": "commander_host", "modes": ["legacy"], "targets": targets})

    def test_app_scores_require_separate_acquisition_even_with_a_pass_summary(self):
        def identity(path):
            data = path.read_bytes()
            return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(), "size_bytes": len(data)}

        def write(directory, name, value):
            path = directory / name
            path.write_text(json.dumps(value), encoding="utf-8")
            return identity(path)

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            producer = write(directory, "producer.json", {"input_lock": InputLock().identity(),
                                                          "status": "pass", "sdk_recipe": {
                "git_commit": "tested", "sha256": "recipe",
                "files": [{**identity(ROOT / "compat/matrix.json"), "path": "compat/matrix.json"}],
            }})
            handoff = write(directory, "lineage.json", {"schema": "qaplet-m3-ci-supply.v1", "status": "pass",
                "source": "tested", "recipe": "recipe", "supplier": producer, "archive": producer,
                "input_lock": identity(ROOT / "toolchains/qaplet.lock.json"),
            })
            lane = write(directory, "lane.json", {"status": "pass", "verified_cases": list(COMMANDER)})
            selection = write(directory, "selection.json", {
                "schema": "qaplet-m3-native-selection.v1", "handoff": handoff,
                "native": {"linux-x64": {"commander": lane, "clack": lane}, "linux-arm64": {"clack": lane}},
            })
            report = directory / "evaluation.json"
            result = subprocess.run([sys.executable, "-B", str(RUNNER), "evaluate", "--selection", selection["path"],
                                     "--report", str(report)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            evidence = json.loads(report.read_bytes())
        self.assertEqual(evidence["status"], "incomplete")
        rows = {row["target"]: row for row in evidence["native"]}
        linux = rows["linux-x64"]
        for app in ("commander", "clack"):
            self.assertEqual(linux[app]["status"], "invalid")
            self.assertIn("independent signed Oracle and npm acquisition originals", linux[app]["reason"])
        self.assertTrue({*COMMANDER, "41-clack-app", "40-commander-host"} <= set(linux["cases"]["not_run"]))
        self.assertEqual(rows["linux-arm64"]["clack"]["status"], "invalid")
        self.assertIn("independent signed Oracle and npm acquisition originals", rows["linux-arm64"]["clack"]["reason"])
        self.assertIn("41-clack-app", rows["linux-arm64"]["cases"]["not_run"])


if __name__ == "__main__":
    unittest.main()
