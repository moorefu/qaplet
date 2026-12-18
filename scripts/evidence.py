# SPDX-License-Identifier: MIT
"""Read and validate the small JSON-schema vocabulary used by BOOT-01.

This is deliberately not a general JSON Schema implementation. Unknown keywords
fail closed, so expanding the checked schema requires an explicit implementation.
"""

from datetime import datetime
import json
import re


def read_json(path):
    return parse_json(path.read_text(encoding="utf-8"))


def parse_json(text):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=unique_keys)


def validate(value, schema, location="report"):
    supported = {"$schema", "title", "type", "required", "properties", "enum",
                 "minLength", "minItems", "minimum", "pattern", "format", "items"}
    unknown = set(schema) - supported
    if unknown:
        raise ValueError(f"Unsupported schema keywords: {sorted(unknown)}")
    kinds = {"object": dict, "array": list, "string": str, "integer": int,
             "boolean": bool, "null": type(None)}
    allowed = schema.get("type", list(kinds))
    allowed = [allowed] if isinstance(allowed, str) else allowed
    if not any(type(value) is kinds[kind] for kind in allowed):
        raise ValueError(f"{location}: expected {allowed}")
    if "enum" in schema and not any(type(value) is type(item) and value == item for item in schema["enum"]):
        raise ValueError(f"{location}: invalid enum value")
    if isinstance(value, dict):
        missing = set(schema.get("required", [])) - set(value)
        if missing:
            raise ValueError(f"{location}: missing {sorted(missing)}")
        for key, child_schema in schema.get("properties", {}).items():
            if key in value:
                validate(value[key], child_schema, location + "." + key)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            raise ValueError(f"{location}: insufficient items")
        for index, item in enumerate(value):
            validate(item, schema.get("items", {}), f"{location}[{index}]")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0) or ("pattern" in schema and not re.search(schema["pattern"], value)):
            raise ValueError(f"{location}: invalid string")
        if schema.get("format") == "date-time":
            stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                raise ValueError(f"{location}: timestamp requires timezone")
    if type(value) is int and value < schema.get("minimum", value):
        raise ValueError(f"{location}: below minimum")


def validate_report(report, schema_path):
    validate(report, read_json(schema_path))
    cases = report["cases"]
    if len({case["case_id"] for case in cases}) != len(cases):
        raise ValueError("Duplicate case identity")
    if report["status"] == "pass" and any(case["status"] != "pass" for case in cases):
        raise ValueError("Passing report contains non-passing required cases")
    if report["scope"] == "m0" and report["status"] == "pass":
        raise ValueError("BOOT-01 schema cannot certify the full M0 gate")
    if report["scope"] == "environment" and report["status"] == "pass":
        required = {"environment.disk", "environment.uname", "environment.architecture", "environment.kernel",
                    "environment.pages", "environment.distribution", "environment.cpu", "environment.access.source",
                    "environment.access.build", "environment.fresh-shell", "environment.sha256", "environment.tar-create",
                    "environment.tar-extract", "environment.tar-content", "environment.zip-create", "environment.zip-extract",
                    "environment.zip-content", "environment.https-download", "environment.download-sha256", "bootstrap.c-smoke"}
        required.update("environment.tool." + tool for tool in
                        ("make", "cc", "git", "curl", "tar", "gzip", "xz", "unzip", "zip", "sha256sum", "sh", "uname", "getconf"))
        if required - {case["case_id"] for case in cases}:
            raise ValueError("Passing environment report is missing required acceptance cases")


def check_workflow(path):
    workflow = read_json(path)
    if workflow.get("on") != {"workflow_call": {"inputs": {"portable": {"type": "boolean", "required": True}}},
                              "workflow_dispatch": {}} or workflow.get("permissions") != {"contents": "read"}:
        raise ValueError("Bootstrap requires a read-only reusable workflow and manual entry")
    jobs = workflow["jobs"]
    arm, contracts = jobs["bootstrap"], jobs["contracts"]
    if arm.get("runs-on") != "ubuntu-24.04-arm" or contracts.get("runs-on") != "ubuntu-24.04":
        raise ValueError("Ubuntu ARM64 host and x64 contracts required")
    if arm.get("env") != {"CC": "cc"}:
        raise ValueError("Bootstrap compiler must be the Ubuntu system compiler")
    if "if" in arm or contracts.get("if") != "${{ !inputs.portable }}":
        raise ValueError("Only a portable supplier may take over x64 contracts")
    for job, expected in (
        (arm, ["python scripts/foundation.py check-ci", "python scripts/foundation.py doctor",
               "python scripts/foundation.py test-foundation --profile bootstrap",
               "PYTHONPATH=tests/contracts python -m unittest -v test_foundation test_m3_builtin_capabilities test_m3_cjs_root_metadata test_m3_readline_c test_m3_relocated test_pipe_write test_release_alpha test_sdk_temp"]),
        (contracts, ["make check OUT=out/check"]),
    ):
        steps = job["steps"]
        if job.get("continue-on-error") or [s["run"] for s in steps if "run" in s] != expected:
            raise ValueError("Static checks must precede compilation and the selected host contracts")
        for step in steps:
            if "if" in step and "run" in step or (step.get("continue-on-error") and
                                                  step.get("run") != "python scripts/foundation.py doctor"):
                raise ValueError("Selected contracts cannot be skipped or ignored")
        if not any(s.get("uses", "").startswith("actions/upload-artifact@") and s.get("if") == "${{ always() }}"
                   and s.get("with", {}).get("if-no-files-found") == "error" for s in steps):
            raise ValueError("Retain host evidence even on failure")
    return {"jobs": list(jobs), "validation": "Local bootstrap workflow contract"}
