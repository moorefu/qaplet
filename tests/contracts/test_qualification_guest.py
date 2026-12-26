from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import qualification_guest as guest
from workflow_support import EvidencePaths, identity, read_json, write_json


SOURCE = "a" * 40
CI = {"commit": SOURCE, "run_id": "101", "run_attempt": "3"}
OLD_CACHE = "/original/.cache/guests"
OLD_ORACLE = "/runner/.cache/node-oracle/v24.21.0"


def original(path, recorded):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(path.name.encode())
    return {**identity(path), "path": recorded}


class GuestContracts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name).resolve()
        self.root, self.stage, self.support, self.cache, self.output = (
            base / name for name in ("product", "stage", "support", ".cache/guests", "output"))
        self.supply = self.stage / "m3-ubuntu-supply"
        supplier = self.supply / "sdk/build.json"
        write_json(supplier, {"ci": CI, "sdk_recipe": {"git_commit": SOURCE}, "controlled_probe": False})
        write_json(self.supply / "lineage.json", {"source": SOURCE, "supplier": identity(supplier),
                   "schema": "qaplet-m3-ci-supply.v1", "status": "pass"})
        self.oracle = self.stage / "m3-oracle-inputs/.cache/node-oracle/v24.21.0"
        archive = "node-v24.21.0-linux-arm64.tar.xz"
        write_json(self.root / "toolchains/node-oracle.lock.json", {"version": "v24.21.0",
                   "targets": {"linux-arm64": {"archive": archive}}})
        self.acquisition = self.stage / "m3-oracle-inputs/out/m3-ci/oracle/acquisition.json"
        checksums = original(self.oracle / "SHASUMS256.txt", OLD_ORACLE + "/SHASUMS256.txt")
        signature = original(self.oracle / "SHASUMS256.txt.sig", OLD_ORACLE + "/SHASUMS256.txt.sig")
        (self.oracle / archive).write_bytes(b"archive")
        keyring = original(self.acquisition.parent / "release-key.gpg", "/runner/release-key.gpg")
        logs = {stream: original(self.acquisition.parent / f"acquisition-raw/signature.{stream}.log", "/runner/" + stream)
                for stream in ("stdout", "stderr")}
        write_json(self.acquisition, {"ci": CI, "status": "pass", "checksums": checksums,
                                      "signature": {"original": signature, "keyring": keyring, "command": {"logs": logs}}})
        self.npm = {"source_commit": SOURCE, "status": "pass", "packages": ["sample"], "graph": {"sample": []}}
        write_json(self.stage / "m3-npm-inputs/out/m3-ci/npm/acquisition.json", {**self.npm, "command": "fetch"})
        self.npm_cache = self.stage / "m3-npm-inputs/.cache/npm-m3-02"
        self.npm_cache.mkdir(parents=True)
        script = original(self.support / "45-arm64-python.py", "/old/support/45-arm64-python.py")
        runtime = "m3-python-arm64-20261031/python-runtime-v2.tar.gz"
        self.bundle = original(self.cache / runtime, OLD_CACHE + "/" + runtime)
        self.python = self.support / "45-arm64-python-v2.json"
        write_json(self.python, {"source": script, "bundle": self.bundle, "metadata": [], "packages": []})
        metadata = {key: original(self.cache / "inputs" / key, OLD_CACHE + "/inputs/" + key)
                    for key in ("release", "index")}
        library = "node-oracle-arm64-20261031/libm.so.6"
        self.library = original(self.cache / library, "/other/.cache/guests/" + library)
        write_json(self.support / "45-arm64-oracle-libraries.json",
                   {"members": [self.library], "metadata": metadata, "packages": {}})
        self.calls = []
        self.failure = None

    def execute(self, **kwargs):
        with patch.object(guest.sys, "platform", "linux"), patch.object(
                guest.platform, "freedesktop_os_release", return_value={"ID": "ubuntu"}), patch.object(
                guest.subprocess, "run", side_effect=self.command):
            return guest.execute(self.root, self.stage, self.cache, self.support, self.output, **kwargs)

    def command(self, argv, *, cwd, check, env, stdin):
        self.assertTrue(check)
        self.assertEqual(cwd, self.root)
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertNotIn("GH_TOKEN", env)
        script, operation, *options = argv[2:]
        self.calls.append(argv[2:])
        if operation == "materialize":
            target = self.output / "npm/materialized"
            self.assertEqual(argv[2:], ["scripts/npm_inputs.py", "materialize", "--cache", str(self.npm_cache),
                             "--output", str(target), "--report", str(target) + ".json"])
            write_json(target.with_suffix(".json"), self.npm)
        elif operation.startswith("export"):
            path = Path(options[options.index("--output") + 1])
            files = [{**self.bundle, "guest_path": "/payload/platform/python.tar.gz"}] if path.name == "export.json" else []
            write_json(path, {"commands": [{"case_id": path.parent.name}], "files": files})
        else:
            self.assertEqual((script, operation), ("scripts/arm64_guest.py", "run"))
            manifest = Path(options[options.index("--manifest") + 1])
            lane = manifest.parent.name
            if lane in guest.ENDURANCE and hasattr(self, "pair"):
                self.assertTrue((self.output / "mixed-c/guest.json").is_file())
                self.pair.wait(timeout=5)
            if lane == "platform-oracle" and self.failure == "exit":
                raise subprocess.CalledProcessError(2, argv)
            if lane == "tty" and self.failure == "missing":
                return
            facts = {"os": "Linux", "architecture": "aarch64", "execution_mode": "emulated-system",
                     "page_size": 4096 if self.failure == "page" else 65536, "page_size_alias": 65536, "smaps_kib": 64}
            write_json(Path(options[options.index("--report") + 1]), {
                "report_kind": "arm64-guest", "report_id": "same" if self.failure == "duplicate" else lane,
                "manifest": identity(manifest), "status": "pass", "guest": facts,
                "cases": [{"case_id": item["case_id"], "status": "fail" if self.failure == "case" else "pass"}
                          for item in read_json(manifest)["commands"]]})

    def test_single_boot_page_delta_retains_pipe_regressions_and_short_watchdog(self):
        commands = guest.delta_commands()
        self.assertEqual([c["case_id"] for c in commands], [
            "pages64k.facts", "pages64k.suite", "pages64k.shell-header",
            "m2-stdio.pipe.backpressure", "qaplet-host.m2-process-js-partial",
            "m2-cli.signal.SIGINT.output", "m2-cli.signal.SIGINT.help",
            "m2-cli.signal.SIGTERM.output", "m2-cli.signal.SIGTERM.help",
            "qaplet-host.facts", "m2-stdio.facts", "m2-process.facts", "m2-tty.facts", "m2-waker.facts",
            "hello.facts", "quickjs-eval.facts", "native-io.facts"])
        self.assertEqual(commands[3]["argv"][-1], "--page-backpressure")
        self.assertTrue(all(c["argv"][0] == "/payload/m2-guest-capture.sh" for c in commands[5:9]))
        digest = "ab" * 32
        with patch.object(guest.sys, "platform", "linux"), patch.object(
                guest.platform, "freedesktop_os_release", return_value={"ID": "ubuntu"}), patch.object(
                guest.subprocess, "run", side_effect=self.command), patch("foundation.ROOT", self.root), patch.object(
                guest, "build_delta_manifest", return_value={"commands": commands, "sdk_development_plan_id": digest}):
            self.assertEqual(guest.execute_delta(self.supply, self.cache, self.output, digest),
                             (self.output / "manifest.json", self.output / "guest.json"))
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(self.calls[0][-4:], ["--command-timeout", "30", "--timeout", "600"])
            with self.assertRaises(FileExistsError):
                guest.execute_delta(self.supply, self.cache, self.output, digest)
            self.failure = "page"
            with self.assertRaisesRegex(ValueError, "Incomplete ARM64"):
                guest.execute_delta(self.supply, self.cache, self.output / "bad", digest)
            self.assertEqual(len(self.calls), 2)
        with self.assertRaises(ValueError):
            guest.build_delta_manifest(self.supply, self.cache, "a" * 64)


    def test_page_variant_requires_the_event_plan_and_original_portable_manifest(self):
        from verification_plan import build_semantic_plan
        from verification_producer import build

        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="integration",
                                        commit=SOURCE, run_context={"GITHUB_RUN_ID": "101", "GITHUB_RUN_ATTEMPT": "3"}))
        plan["artifacts"] = ["portable_supply", "page_variant"]
        plan["page_size"] = 65536
        page = self.root / "page"
        for name in (*guest.page_images(65536), *guest.page_reports(65536).values(),
                     *("pages64k/evidence/" + "a" * 36 + "/pages64k-native-wrong-environment." + stream + ".log"
                       for stream in ("stdout", "stderr"))):
            original(page / name, name)
        self.assertIn("linux-arm64", plan["targets"])
        selected = self.stage / "plan.json"
        write_json(selected, plan)
        build(plan, page, scan=True)
        digest = identity(page / "manifest.json")["sha256"]

        def rebuild(argv, **unused):
            write_json(argv[-1], plan)

        environment = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_EVENT_PATH="event.json", GITHUB_REF="main")
        with patch.dict(guest.os.environ, environment), patch.object(guest.subprocess, "run", side_effect=rebuild):
            _, manifest = guest.hosted_delta(page, selected, digest)
            self.assertEqual(manifest.file_sha, digest)
            with self.assertRaisesRegex(ValueError, "portable supply manifest"):
                guest.hosted_delta(page, selected, "ef" * 32)
            for change in (dict(workloads=[]), dict(source=dict(plan["source"], attempt="4")),
                           dict(execution_mode="assemble"), dict(artifacts=["guest_payload"])):
                write_json(selected, dict(plan, **change))
                with self.assertRaisesRegex(ValueError, "page variant event plan"):
                    guest.hosted_delta(page, selected, digest)

            write_json(selected, plan)
            with self.assertRaisesRegex(ValueError, "page variant event plan"):
                guest.hosted_delta(page, selected, digest, 4096)
            (page / "sdk/artifacts/qaplet.com").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "input differs"):
                guest.hosted_delta(page, selected, digest)
            (page / "sdk/artifacts/qaplet-sdk.zip").write_bytes(b"unexpected")
            with self.assertRaisesRegex(ValueError, "unexpected files"):
                guest.hosted_delta(page, selected, digest)

    def test_4k_selection_uses_only_startup_io_and_portable_loader(self):
        from verification_plan import build_semantic_plan
        from verification_producer import build
        from verification_lineage import ProducerManifest

        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="integration", commit=SOURCE))
        plan.update(artifacts=["portable_supply", "page_variant"], page_size=4096)
        names = guest.page_files(4096, None)
        for name in names - {"manifest.json"}:
            original(self.supply / name, name)
        original(self.supply / "npm/extra.tgz", "extra")
        build(plan, self.supply, scan=True)
        digest = identity(self.supply / "manifest.json")["sha256"]
        for size, sha in ((65536, digest), (4096, "ab" * 32)):
            with self.assertRaises(ValueError):
                guest.stage_page_supply(self.supply, self.output, plan, size, sha)
        guest.stage_page_supply(self.supply, self.output, plan, 4096, digest)
        self.assertEqual(identity(self.output / "manifest.json")["sha256"], digest)
        manifest = ProducerManifest(self.output / "manifest.json", SOURCE, plan["plan_id"])
        self.assertEqual(len(names), 12)
        self.assertFalse(any(name.startswith(("sdk/", "npm/", "oracle/", "pages64k/")) for name in names))
        (self.output / "loaders/ape-aarch64.elf").unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            guest.verify_page_supply(self.output, 4096, manifest)

    def test_offline_guest_commands_and_selections(self):
        actual, cases = self.execute()
        self.assertEqual((actual, cases), (self.output / "actual64.json", self.output / "cases64.json"))
        self.assertEqual(len(self.calls), 19)
        exported = {Path(row[-1]).parent.name: row for row in self.calls[1:10]}
        runs = {Path(row[row.index("--report") + 1]).parent.name: row for row in self.calls[10:]}
        self.assertEqual(set(exported), set(runs))
        self.assertEqual(len(runs), 9)
        for lane, row in runs.items():
            self.assertEqual(row[row.index("--page-size") + 1], "65536")
            self.assertEqual(row[row.index("--timeout") + 1], {"single-lifecycle": "3600", "mixed": "600"}.get(lane, "700"))
            self.assertEqual("--long-lifecycle" in row, lane == "single-lifecycle")
            self.assertEqual("--hosted-lineage" in exported[lane], lane in ("public", "mixed-c", "checkpoint", "tty"))
            self.assertEqual("--paths" in exported[lane], lane in ("signed-node", "tty", "platform-product", "platform-oracle"))
        for lane, side in (("tty", "sdk"), ("platform-product", "product"), ("platform-oracle", "oracle")):
            self.assertEqual(exported[lane][2:4], ["--side", side])
            runtime, = read_json(self.output / lane / "manifest.json")["files"]
            self.assertEqual(runtime["path"], str(self.cache / "m3-python-arm64-20261031/python-runtime-v2.tar.gz"))
        self.assertIn(str(self.supply / "resource-termination-c/build.json"), exported["mixed-c"])
        self.assertIn(str(self.supply / "relocated/artifacts/qaplet-node-example.com"), exported["public"])
        self.assertEqual(set(read_json(actual)["lanes"]), {"single-lifecycle", "mixed"})
        selection = read_json(cases)
        self.assertEqual(set(selection["public"]["lanes"]), {"public", "checkpoint", "mixed-c"})
        self.assertEqual(set(selection["platform"]["lanes"]), {"tty", "platform-product", "platform-oracle"})
        self.assertEqual(set(selection["differential"]["lanes"]), {"public", "signed-node"})
        self.assertEqual(selection["public"]["lanes"]["public"], selection["differential"]["lanes"]["public"])
        for lane, pair in selection["platform"]["lanes"].items():
            self.assertEqual(pair["guest_report"], identity(self.output / lane / "guest.json"))
            self.assertEqual(pair["manifest"], identity(self.output / lane / "manifest.json"))
        inputs = selection["platform"]["inputs"]
        self.assertEqual(inputs["python_report"], identity(self.python))
        self.assertEqual(inputs["npm_report"], identity(self.output / "npm/materialized.json"))
        paths = EvidencePaths(read_json(self.output / "paths.json"), self.output)
        self.assertEqual(paths.resolve("/old/support/45-arm64-python.py"), self.support / "45-arm64-python.py")
        self.assertEqual(paths.resolve(self.library["path"]), self.cache / "node-oracle-arm64-20261031/libm.so.6")
        self.assertEqual(paths.resolve(OLD_ORACLE + "/SHASUMS256.txt"), Path(inputs["oracle_cache"]) / "SHASUMS256.txt")
        self.assertFalse((self.oracle / "executables").exists())

    def test_full_exports_and_concurrent_guests_have_independent_paths_and_timings(self):
        self.pair = Barrier(2)
        timings = {}
        self.execute(timings=timings, parallel=True)
        exports = {Path(row[-1]).parent.name: row for row in self.calls[1:10]}
        runs = {Path(row[row.index("--report") + 1]).parent.name: row for row in self.calls[10:]}
        self.assertEqual(len(self.calls[10:]), 9)
        self.assertEqual(set(exports), set(runs))
        self.assertEqual(len(runs), 9)
        self.assertEqual(set(timings), {"npm", *("export/" + key for key in runs), *("run/" + key for key in runs)})
        for lane, row in exports.items():
            self.assertNotIn("--development-profile", row)
            self.assertEqual("--long-lifecycle" in runs[lane], lane == "single-lifecycle")
        self.assertFalse(any(value < 0 for value in timings.values()))

    def test_failed_parallel_guest_prevents_both_selections(self):
        self.pair, self.failure = Barrier(2), "exit"
        with self.assertRaises(subprocess.CalledProcessError):
            self.execute(parallel=True)
        self.assertFalse((self.output / "cases64.json").exists())
        self.assertFalse((self.output / "actual64.json").exists())

    def test_platform_retains_observers_but_binds_copied_payloads_to_originals(self):
        directory = self.root / "out/tty"
        supply = self.root / "out/stage/m3-ubuntu-supply"
        host = supply / "tty-c/artifacts/qaplet-node-tty.com"
        copied = original(host, str(directory / "inputs/platform/qaplet-node-tty.com"))
        observer = {"guest_path": "/payload/platform/run.sh", "path": str(directory / "inputs/platform/run.sh")}
        write_json(directory / "export.json", {"files": [
            {**copied, "guest_path": "/payload/platform/qaplet-node-tty.com"}, observer]})
        inputs = {"oracle_cache": str(self.oracle), "python_cache": str(self.cache)}
        manifest = directory / "manifest.json"
        guest.platform_manifest(manifest, self.bundle, inputs, supply)
        restored, retained = read_json(manifest)["files"]
        self.assertEqual(restored["path"], str(host))
        self.assertEqual(retained, observer)
        host.write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            guest.platform_manifest(manifest, self.bundle, inputs, supply)

    def test_wrong_attempt_or_commit_rejected_before_execution(self):
        for key in ("run_id", "run_attempt", "commit"):
            with self.subTest(key=key):
                write_json(self.acquisition, {**read_json(self.acquisition), "ci": {**CI, key: "2"}})
                with self.assertRaises(ValueError):
                    self.execute()
        self.assertFalse(self.calls)

    def test_no_selections_for_incomplete_guests(self):
        for reason in ("exit", "page", "missing", "duplicate", "case"):
            with self.subTest(reason=reason):
                self.output = self.root.parent / reason
                self.failure = reason
                with self.assertRaises((ValueError, FileNotFoundError, subprocess.CalledProcessError)):
                    self.execute()
                self.assertFalse((self.output / "cases64.json").exists())
                self.assertFalse((self.output / "actual64.json").exists())

    def test_missing_support_or_changed_local_copy_stops_before_commands(self):
        self.support = self.root / "missing"
        with self.assertRaises(ValueError):
            self.execute()
        self.support = self.python.parent
        (self.support / "45-arm64-python.py").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse(self.calls)

    def test_ubuntu_only_and_fresh_absolute_output(self):
        with patch.object(guest.sys, "platform", "win32"), self.assertRaisesRegex(ValueError, "Ubuntu"):
            guest.execute(self.root, self.stage, self.cache, self.support, self.output)
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            self.execute()
        self.output = Path("relative")
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse(self.calls)


if __name__ == "__main__":
    unittest.main()
