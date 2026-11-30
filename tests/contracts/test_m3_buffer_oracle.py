"""Native Oracle coverage uses the same Buffer files as the ticket acceptance runner."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from node_buffer_acceptance import NUMERIC_CASES, TEXT_CASES


class BufferOracleContract(unittest.TestCase):
    def test_native_catalog_routes_the_original_public_buffer_cases(self):
        suite = "tests/fixtures/node-oracle/buffer-suite.json"
        matrix = json.loads((ROOT / "compat/matrix.json").read_bytes())
        declared = {case for entry in matrix["entries"] for case in entry["cases"]}
        sources = {case["id"]: case["source"] for case in matrix["cases"]}
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "catalog.json"
            result = subprocess.run([sys.executable, str(ROOT / "scripts/m3_native_matrix.py"),
                                     "catalog", "--report", str(report)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            catalog = json.loads(report.read_bytes())

        originals = {}
        for ticket, cases in (("09", TEXT_CASES), ("10", NUMERIC_CASES)):
            for name in cases:
                path = Path(name)
                case_id = f"{ticket}-{path.stem}"
                source = f"tests/fixtures/node-buffer/{name if path.suffix else name + '.mjs'}"
                originals[case_id] = source
                if case_id in declared:
                    with self.subTest(case=case_id):
                        self.assertEqual(catalog["cases"][case_id]["route"], {"suite": suite, "cases": [case_id]})
                        self.assertTrue(all(case_id in row["case_ids"] for row in catalog["native"]))

        manifest = json.loads((ROOT / suite).read_bytes())["cases"]
        self.assertCountEqual([case["id"] for case in manifest], originals)
        for case in manifest:
            case_id = case["id"]
            with self.subTest(case=case_id):
                fixture = (ROOT / suite).parent / case["fixture"]
                source = fixture.resolve().relative_to(ROOT).as_posix()
                self.assertEqual(source, originals[case_id])
                if case_id in sources:
                    self.assertEqual(source, sources[case_id])
                self.assertEqual(case["stdio"], "regular-files")
                self.assertEqual(case["contract"], {"exit_code": 0, "stdout": "raw", "stderr": "empty"})

        for case_id in ("09-buffer-public-c", "10-numeric-public-c", "10-numeric-nan-profile"):
            self.assertIsNone(catalog["cases"][case_id]["route"])

        def cases_for(entry_id):
            return {case_id for case_id, case in catalog["cases"].items()
                    if entry_id in case.get("declarations", {}).get("linux-x64", [])}

        self.assertEqual(cases_for("09-node-buffer-Buffer-allocUnsafe"), {"09-buffer-public-c"})
        self.assertEqual(cases_for("09-node-buffer-Buffer-prototype-copy"), {"09-text", "09-copy-edges"})
        for method in ("equals", "compare"):
            self.assertEqual(cases_for(f"09-node-buffer-Buffer-prototype-{method}"), {"09-text"})
        self.assertEqual(cases_for("10-prototype-readDoubleBE"), {
            "10-numeric-floats", "10-numeric-errors", "10-numeric-receivers", "10-numeric-nan-profile",
        })
        self.assertIn("10-numeric-coercion", cases_for("10-prototype-writeUInt8"))
        self.assertEqual(cases_for("10-prototype-writeUint8"), {
            "10-numeric-integers", "10-numeric-errors", "10-numeric-receivers", "10-numeric-aliases",
        })


if __name__ == "__main__":
    unittest.main()
