# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from m45.samples import additional, check


class AdditionalCases(unittest.TestCase):
    def setUp(self):
        self.original = check.read_samples((additional.HERE / "matrix.json").read_bytes())
        self.raw = (additional.HERE / "additional.json").read_bytes()
        self.projects = {
            project: {"packages": {
                "node_modules/" + name: {"name": name, "version": case[0]}
                for name, case in group.items()
            }} for project, group in json.loads(self.raw).items()
        }

    def test_distinct_cases_and_expected_values_are_pinned(self):
        extra = additional.read_cases(self.raw, self.original, self.projects)
        names = {name for group in [*self.original.values(), *extra.values()] for name in group}
        self.assertEqual(len(names), 48)
        for altered in (self.raw.replace(b"413", b"412"), self.raw.replace(b'"vary"', b'"etag"')):
            with self.assertRaisesRegex(ValueError, "20-case matrix"):
                additional.read_cases(altered, self.original, self.projects)

    def test_reject_overlap_and_unexpected_dependency(self):
        self.original["express"]["raw-body"] = ["cjs", True]
        with self.assertRaisesRegex(ValueError, "Duplicate package"):
            additional.read_cases(self.raw, self.original, self.projects)
        del self.original["express"]["raw-body"]
        self.projects["express"]["packages"]["node_modules/raw-body"]["version"] = "0.0.0"
        with self.assertRaisesRegex(ValueError, "Unexpected locked package"):
            additional.read_cases(self.raw, self.original, self.projects)

    def test_exit_zero_with_api_exception_is_a_gap_only_with_valid_control(self):
        error = {"exit": 0, "record": {"stage": "call", "error": "TypeError"}}
        value = {"exit": 0, "record": {"value": [1, True]}}
        self.assertEqual(check.classify(value, error, [1, True]), ("gap", "call_error"))
        self.assertEqual(check.classify(value, error, [1, 1]), ("unknown", "invalid_node_control"))
        self.assertEqual(check.classify(value, {"exit": "timeout"}, [1, True]), ("unknown", "timeout"))
