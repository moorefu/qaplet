"""Full-system guest CLI contracts; no mocked kernel or page measurements."""
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from input_fixtures import current_fixture_scope

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/arm64_guest.py"
sys.path.insert(0, str(ROOT / "scripts"))
from build_ape import BuildError, identity
import arm64_guest
import pages64k
import sdk_guest


class ARM64GuestContract(unittest.TestCase):
    def test_guest_base_key_uses_selected_profile_and_signed_input_identities(self):
        keys = set()
        for page_size in (4096, 65536):
            spec = arm64_guest.base_spec(page_size)
            self.assertEqual(spec["page_size"], page_size)
            self.assertEqual(spec["arch"], "aarch64")
            self.assertEqual(set(spec["rootfs_files"]), {"bin/busybox", "usr/bin/getconf",
                "lib/ld-linux-aarch64.so.1", "lib/aarch64-linux-gnu/libc.so.6"})
            key = arm64_guest.base_key(page_size)
            keys.add(key)
            for member in ("rootfs", "image", "compressed_kernel", "config"):
                changed = deepcopy(spec)
                changed[member]["sha256"] = "a" * 64
                self.assertNotEqual(hashlib.sha256(arm64_guest.base_manifest(changed)).hexdigest(), key)
        self.assertEqual(len(keys), 2)

    def test_newc_base_excludes_dynamic_files_and_overlay_cannot_replace_it(self):
        mode = 0o100755
        static = {"bin/busybox": (mode, b"static")}
        dynamic = {"init": (mode, b"runtime"), "payload/bin/probe": (mode, b"probe")}
        base = arm64_guest.cpio(static, section="base")
        self.assertEqual(base, gzip.decompress(arm64_guest.cpio(static)))
        self.assertEqual(len(base) % 512, 0)
        overlay = gzip.decompress(arm64_guest.cpio(dynamic, section="overlay"))
        for marker in (b"bin/busybox", b"bin/sh", b"dev/console"):
            self.assertIn(marker, base)
            self.assertNotIn(marker, overlay)
        for marker in (b"runtime", b"payload/bin/probe"):
            self.assertIn(marker, overlay)
            self.assertNotIn(marker, base)
        for name in ("bin/busybox", "payload/../bin/sh", "/payload/probe", "payload//other"):
            with self.assertRaises(BuildError):
                arm64_guest.cpio({**dynamic, name: (mode, b"invalid")}, section="overlay")

    def test_self_reported_base_manifest_and_dynamic_content_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp).resolve()
            lock = arm64_guest.read_json(arm64_guest.LOCK)
            profile = lock["profiles"]["65536"]
            root = cache / "unpacked" / profile["id"]
            for name in [*arm64_guest.base_members(profile, lock).values(), "Image", "base.cpio"]:
                member = root / name
                member.parent.mkdir(parents=True, exist_ok=True)
                member.write_bytes(b"replacement")
            forged = arm64_guest.base_spec(65536)
            forged["rootfs"].update(size_bytes=len(b"replacement"), sha256=hashlib.sha256(b"replacement").hexdigest())
            (root / "base.json").write_bytes(arm64_guest.base_manifest(forged))
            with self.assertRaisesRegex(BuildError, "base.json"):
                arm64_guest.verify_base(cache, 65536)
            (root / "base.json").write_bytes(arm64_guest.base_manifest(arm64_guest.base_spec(65536)))
            with self.assertRaisesRegex(BuildError, "locked rootfs"):
                arm64_guest.verify_base(cache, 65536)
            (root / "plan.json").touch()
            with self.assertRaisesRegex(BuildError, "Unexpected guest base entry"):
                arm64_guest.verify_base(cache, 65536)

    def test_direct_or_merged_deep_export_binds_producer_lock_and_scope(self):
        from core_gate import Evidence
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            evidence = Evidence({}, root)
            selected = {"controlled_probe": True, "input_lock": {"input_id": "current"}}
            producer = root / "build.json"
            producer.write_text(json.dumps(selected), encoding="utf-8")
            reference = identity(producer)
            original = dict(selected, status="pass", report_kind="pages64k-validation", page_size=65536,
                            producer=reference, commands=pages64k.guest_commands())
            export = root / "export.json"
            export.write_text(json.dumps(original), encoding="utf-8")
            other = root / "startup.json"
            other.write_text("{}", encoding="utf-8")
            merged = {"input_manifests": [identity(other), identity(export)]}
            for payload in (original, merged):
                self.assertEqual(pages64k.selected_export(evidence, payload, dict(selected, producer=reference)), original)
                for changed, ref in ((selected, dict(reference, sha256="0"*64)),
                                     (dict(selected, input_lock={}), reference),
                                     (dict(selected, controlled_probe=False), reference)):
                    with self.assertRaisesRegex(BuildError, "export differs"):
                        pages64k.selected_export(evidence, payload, dict(changed, producer=ref))
            original_ref = identity(export)
            export.write_text(json.dumps(dict(original, producer=identity(other))), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256/size mismatch"):
                pages64k.bound_manifest(evidence, original_ref)
            for ref in (str(export), {"path": str(export)},
                        {k: v for k, v in original_ref.items() if k != "sha256"},
                        {k: v for k, v in original_ref.items() if k != "size_bytes"}):
                with self.assertRaisesRegex(BuildError, "manifest reference"):
                    pages64k.bound_manifest(evidence, ref)
                with self.assertRaisesRegex(BuildError, "manifest reference"):
                    pages64k.selected_export(evidence, {"input_manifests": [ref]}, dict(selected, producer=reference))

    def test_deep_probe_rejects_substitution_even_when_the_selected_ape_is_present(self):
        commands = {row["case_id"]: row for row in pages64k.guest_commands()}
        cases = {name: {"argv": list(row["argv"]), "cwd": "/", "timeout_seconds": 30,
                        "expected": {"expected_exit_code": 0}} for name, row in commands.items()}
        pages64k.check_probe_commands(commands, cases)
        for name in commands:
            for change_manifest in (False, True):
                with self.subTest(name=name, change_manifest=change_manifest):
                    changed = deepcopy(cases)
                    changed[name]["argv"][-2] = "/payload/other.com"
                    manifest = deepcopy(commands)
                    if change_manifest:
                        manifest[name]["argv"] = changed[name]["argv"]
                    with self.assertRaisesRegex(BuildError, "invocation differs"):
                        pages64k.check_probe_commands(manifest, changed)

    def test_missing_locked_inputs_are_blocked_without_fetch_or_qemu(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            result = subprocess.run([sys.executable, str(CLI), "verify", "--cache", str(work / "absent"),
                                     "--report", str(work / "report.json")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["cases"], [])
            self.assertEqual(report["commands"], [])
            self.assertFalse((work / "absent").exists())

    def test_changed_payload_is_rejected_before_any_guest_or_input_tool(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            payload = work / "probe.com"
            payload.write_bytes(b"original-artifact")
            digest = hashlib.sha256(payload.read_bytes()).hexdigest()
            payload.write_bytes(b"changed-artifact")
            manifest = work / "manifest.json"
            manifest.write_text(json.dumps({"schema_version": 1, "page_size": 65536,
                "files": [{"path": str(payload), "guest_path": "/payload/probe.com", "sha256": digest}],
                "commands": [{"case_id": "probe", "argv": ["/payload/probe.com"], "expected_exit_code": 0}]}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(CLI), "run", "--manifest", str(manifest),
                "--cache", str(work / "absent"), "--report", str(work / "report.json")], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertIn("SHA-256", report["reason"])
            self.assertEqual(report["commands"], [])
            self.assertEqual(report["cases"], [])
            self.assertFalse((work / "absent").exists())

    def test_wrong_page_evidence_cannot_satisfy_deep_probe_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            producer = work / "producer.json"
            guest = work / "guest.json"
            current, probe, options = current_fixture_scope()
            producer.write_text(json.dumps({"status": "pass", "input_lock": current, "controlled_probe": probe}), encoding="utf-8")
            guest.write_text(json.dumps({"status": "pass", "report_kind": "arm64-guest", "guest": {
                "os": "Linux", "architecture": "aarch64", "page_size": 4096, "execution_mode": "emulated-system"}}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(ROOT / "scripts/pages64k.py"), "verify-guest",
                "--input-report", str(producer), "--guest-report", str(guest), "--report", str(work / "report.json"),
                *options],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertIn("65536", report["reason"])
            self.assertEqual(report["cases"], [])

    def test_combining_guest_suites_rejects_conflicting_payload_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            manifests = []
            for index, content in enumerate((b"first", b"different")):
                payload = work / (str(index) + ".com")
                payload.write_bytes(content)
                path = work / (str(index) + ".json")
                path.write_text(json.dumps({"schema_version": 1, "page_size": 65536,
                    "files": [{"path": str(payload), "guest_path": "/payload/shared.com", "sha256": hashlib.sha256(content).hexdigest()}],
                    "commands": [{"case_id": "case" + str(index), "argv": ["/payload/shared.com"], "expected_exit_code": 0}]}), encoding="utf-8")
                manifests.append(path)
            result = subprocess.run([sys.executable, str(CLI), "merge-manifests", "--input-manifest", str(manifests[0]),
                "--input-manifest", str(manifests[1]), "--manifest", str(work / "combined.json"), "--report", str(work / "report.json")],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertIn("Conflicting", report["reason"])
            self.assertFalse((work / "combined.json").exists())
            self.assertEqual(report["commands"], [])

    def test_combining_suites_preserves_unicode_argv_and_rejects_duplicate_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            payload = work / "原生 空格.com"
            payload.write_bytes(b"same artifact")
            files = [{"path": str(payload), "guest_path": "/payload/进程 空格/probe.com",
                      "sha256": hashlib.sha256(payload.read_bytes()).hexdigest()}]
            paths = [work / "first.json", work / "second.json"]
            for index, path in enumerate(paths):
                path.write_text(json.dumps({"schema_version": 1, "page_size": 65536, "files": files,
                    "commands": [{"case_id": "case" + str(index), "argv": [files[0]["guest_path"], "参数 空格"], "expected_exit_code": 0}]}), encoding="utf-8")
            argv = [sys.executable, str(CLI), "merge-manifests", "--input-manifest", str(paths[0]),
                    "--input-manifest", str(paths[1]), "--manifest", str(work / "combined.json"), "--report", str(work / "report.json")]
            result = subprocess.run(argv, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            combined = json.loads((work / "combined.json").read_text(encoding="utf-8"))
            self.assertEqual(len(combined["files"]), 1)
            self.assertEqual([item["case_id"] for item in combined["commands"]], ["case0", "case1"])
            self.assertEqual(combined["commands"][1]["argv"], ["/payload/进程 空格/probe.com", "参数 空格"])
            changed = json.loads(paths[1].read_text(encoding="utf-8"))
            changed["commands"][0]["case_id"] = "case0"
            paths[1].write_text(json.dumps(changed), encoding="utf-8")
            result = subprocess.run(argv, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            report = json.loads((work / "report.json").read_text(encoding="utf-8"))
            self.assertIn("Duplicate", report["reason"])
            self.assertEqual(report["commands"], [])


@unittest.skipUnless(sys.platform == "linux" and os.environ.get("QAPLET_GUEST_CACHE"),
                     "Explicit locked guest cache required for controlled QEMU boundary fixture")
class GuestTransportContract(unittest.TestCase):
    def run_fixture(self, mode, manifest=None):
        work = manifest.parent if manifest is not None else self.temporary_directory()
        options = ["--sdk-64k", "--timeout", "2400", "--command-timeout", "60"] if mode.startswith("sdk-") else []
        if manifest is None:
            payload = work / "probe"
            payload.write_bytes(b"controlled boundary fixture")
            files = [{"guest_path": "/payload/probe", **identity(payload)}]
            commands = [{"case_id": "probe", "argv": ["/payload/probe"], "expected_exit_code": 7,
                         "expected_stdout": "fixture\n", "expected_stderr": ""}]
            if mode == "sdk-late-success":
                commands[0]["timeout_seconds"] = 1
                files.append({**files[0], "guest_path": "/payload/ape-aarch64.elf"})
                commands.append({"case_id": "qaplet-host.m3-cjs",
                                 "argv": ["/payload/ape-aarch64.elf", "/payload/qaplet-host.com", "--m3-cjs",
                                          "/payload/sdk/modules/cjs-entry.cjs"],
                                 "timeout_seconds": 1800, "expected_exit_code": 0})
            manifest = work / "manifest.json"
            manifest.write_text(json.dumps({"schema_version": 1, "page_size": 65536,
                                           "files": files, "commands": commands}), encoding="utf-8")
        executable = work / "qemu-system-aarch64"
        executable.write_bytes((ROOT / "tests/contracts/guest_transport_fixture.py").read_bytes())
        executable.chmod(0o755)
        process = subprocess.run([sys.executable, str(CLI), "run", "--manifest", str(manifest),
            "--qemu", str(executable), "--cache", os.environ["QAPLET_GUEST_CACHE"],
            "--report", str(work / "report.json"), *options], capture_output=True, text=True, timeout=60,
            env={**os.environ, "QAPLET_TRANSPORT_FIXTURE": mode})
        return process, json.loads((work / "report.json").read_text(encoding="utf-8"))

    def temporary_directory(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name)

    def test_sdk_64k_consume_binds_combined_report_to_executed_command(self):
        work = self.temporary_directory()
        distribution = work / "distribution"
        commands = [
            {"case_id": "qaplet-host.facts", "argv": ["/payload/ape-aarch64.elf", "/payload/qaplet-host.com", "--facts"],
             "expected_exit_code": 0, "expected_stdout": "", "expected_stderr": ""},
            {"case_id": "qaplet-host.m3-cjs",
             "argv": ["/payload/ape-aarch64.elf", "/payload/qaplet-host.com", "--m3-cjs", "/payload/sdk/modules/cjs-entry.cjs"],
             "timeout_seconds": 1800, "expected_exit_code": 0, "expected_stdout": "", "expected_stderr": ""},
        ]
        item = {"input_lock": {"fixture": True}, "sdk": {"components": [], "sha256": "fixture-sdk"},
                "sdk_recipe": {"git_commit": "fixture-source", "sha256": "fixture-recipe"}, "package": {},
                "distribution": []}
        for name in ("ape-aarch64.elf", "qaplet-host.com", "qaplet.com", "qaplet-example.com",
                     "qaplet-m2-example.com", "sdk/m2-example-input.bin"):
            path = distribution / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name, encoding="utf-8")
            item["distribution"].append({"file": name, **identity(path)})
        probe = work / "extra"
        probe.write_bytes(b"controlled extra command")

        def write_document(path, data):
            path.write_text(json.dumps(data), encoding="utf-8")
            return identity(path)

        producer = write_document(work / "producer.json", item)
        with patch.object(sdk_guest, "catalog", return_value=commands):
            selected = sdk_guest.payload(item, distribution, 65536)
            exported = write_document(work / "exported.json", selected)
            combined = {**selected, "input_manifests": [exported],
                "files": [*selected["files"], {"guest_path": "/payload/probe", **identity(probe)}],
                "commands": [*commands, {"case_id": "probe", "argv": ["/payload/probe"], "timeout_seconds": 1,
                    "expected_exit_code": 7, "expected_stdout": "fixture\n", "expected_stderr": ""}]}
            manifest = work / "combined.json"
            write_document(manifest, combined)
            selection = write_document(work / "selection.json", {
                "schema_version": 1, "report_kind": "qaplet-sdk-guest-selection", "page_size": 65536,
                "producer_report": producer, "distribution_root": str(distribution),
                "input_lock": item["input_lock"], "sdk_sha256": item["sdk"]["sha256"],
                "sdk_recipe_sha256": item["sdk_recipe"]["sha256"], "qaplet_commit": item["sdk_recipe"]["git_commit"],
                "package": item["package"], "manifest": exported})

            def consume(guest):
                report = {}
                sdk_guest.consume({"schema_version": 1, "profile": "sdk-guest", "selection": selection,
                    "guest_report": write_document(work / "replay-guest.json", guest)}, work, report,
                    item["sdk_recipe"]["git_commit"], verified_producer=(item, producer["path"], distribution))
                return report

            process, guest = self.run_fixture("sdk-valid", manifest)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            facts, cjs, extra = guest["cases"]
            self.assertEqual([case["timeout_seconds"] for case in (facts, cjs, extra)], [60, 1800, 1])
            self.assertTrue(consume(guest)["evidence_verified"])
            process, overlap = self.run_fixture("sdk-overlap", manifest)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            with self.assertRaisesRegex(ValueError, "uptime overlaps"):
                consume(overlap)
            for index, claim, reason in (
                (0, {"timeout_seconds": 1}, "timeout.*qaplet-host.facts"),
                (2, {"argv": ["/payload/probe", "--extra"]}, "invocation.*probe"),
            ):
                with self.subTest(claim=claim):
                    forged = deepcopy(guest)
                    forged["cases"][index].update(claim)
                    with self.assertRaisesRegex(ValueError, reason):
                        consume(forged)

            process, late = self.run_fixture("sdk-late-success", manifest)
            self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
            self.assertEqual(late["reason"], "SDK guest command exceeded deadline: probe")
            probe_case = late["cases"][2]
            self.assertEqual(probe_case["elapsed_centiseconds"], 101)
            late["status"] = probe_case["status"] = "pass"
            with self.assertRaisesRegex(ValueError, "exceeded deadline: probe"):
                consume(late)
            probe_case["timeout_seconds"] = 2
            with self.assertRaisesRegex(ValueError, "timeout.*probe"):
                consume(late)

    def test_complete_guest_journal_survives_a_missing_console_start_record(self):
        # The QEMU process is a controlled system fixture. This tests transport
        # behavior through the public CLI, not kernel or product execution.
        process, report = self.run_fixture("console-loss")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertEqual(report["cases"][0]["started_at"], "2026-11-03T10:55:26Z")
        self.assertEqual(report["qemu"]["protocol"]["transport"], "virtio-serial-journal")
        console = Path(report["qemu"]["serial_log"]["path"]).read_bytes()
        journal = Path(report["qemu"]["protocol"]["log"]["path"]).read_bytes()
        self.assertNotIn(b" CASE probe START ", console)
        self.assertIn(b" CASE probe START 2026-11-03T10:55:26Z\n", journal)

    def test_late_sdk_command_cannot_pass_with_expected_exit_and_output(self):
        process, report = self.run_fixture("sdk-late-success")
        self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
        self.assertEqual(report["reason"], "SDK guest command exceeded deadline: probe")
        probe, cjs = report["cases"]
        self.assertEqual((probe["status"], probe["exit_code"], probe["elapsed_centiseconds"]), ("fail", 7, 101))
        self.assertEqual(probe["actual"]["stdout"], "fixture\n")
        self.assertEqual(cjs["status"], "pass")

    def test_invalid_guest_journal_or_qemu_exit_cannot_claim_success(self):
        for mode, reason in (("missing-start", "Missing complete guest execution"),
                             ("duplicate-start", "Duplicate guest command field"),
                             ("missing-done", "did not complete cleanly"),
                             ("bad-footer", "journal SHA-256/length mismatch"),
                             ("false-success", "failed expected exit contract"),
                             ("missing-channel", "qemu-evidence.log"),
                             ("qemu-fail", "did not complete cleanly")):
            with self.subTest(mode=mode):
                process, report = self.run_fixture(mode)
                self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
                self.assertEqual(report["status"], "fail")
                self.assertIn(reason, report["reason"])


if __name__ == "__main__":
    unittest.main()
