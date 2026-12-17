"""Offline contracts for same-run PR collection and the strict M3 reader boundary."""
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import urllib.error
import uuid
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import ci_m3_replay as replay
import evidence_m3_local_full as full
from workflow_support import identity, read_json, write_json


MERGE, BASE, HEAD = "a" * 40, "b" * 40, "c" * 40
REPO = {"id": 91, "full_name": "example/project"}
API = "https://api.github.com/repos/example/project/actions"
TOKEN = "fixture-read-token"
SIGNED = "https://storage.invalid/signed-secret/"
HOSTED = "/home/runner/work/project/project/out/m3-ci/supply"
TARGETS = ("linux-x64", "win-x64", "linux-arm64", "darwin-arm64", "darwin-x64")
ROLES = ["m3-ubuntu-supply", "m3-ubuntu-sdk", "m3-ubuntu-c-supply", "m3-oracle-inputs", "m3-npm-inputs",
         "m3-typescript-inputs", *(f"m3-native-{part}{target}" for target in TARGETS for part in ("", "oracle-")),
         "m3-soak-linux-x64", "m3-soak-win-x64"]


def encode(value):
    return json.dumps(value).encode("utf-8")


def ref(path, data):
    return {"path": path, "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


PRODUCT = {"source": MERGE, "recipe": "d" * 64, "sdk": "e" * 64}
PRODUCER = {key: ref(HOSTED + "/sdk/" + key, b"sdk") for key in ("supplier", "archive", "cli")}
PRODUCER["handoff"] = ref(HOSTED + "/lineage.json", b"{}")


def archive(files):
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as bundle:
        for name, value in files.items():
            bundle.writestr(name, value)
    return content.getvalue()


def extended(target, change=None):
    win = target == "win-x64"
    prefix = r"D:\a\project\project" if win else "/home/runner/work/project/project"
    supply = prefix + "/out/m3-ci/supply"
    host = {"os": "Windows" if win else "Linux", "cpu": "x86_64", "execution_arch": "x86_64",
            "execution_mode": "native", "kernel": "fixture", "page_size": 4096}
    files = {}
    for lane_name, mode, count in (("full-mixed", "mixed", 10000), ("soak", "soak", 3600)):
        lane_root = prefix + "/out/m3-ci/results/" + lane_name
        cwd = lane_root + "/run"
        common = dict(PRODUCT, host=host, scope="local", mode=mode,
                      producer=ref(supply + "/endurance/report.json", encode(PRODUCER)))
        run = dict(common, **PRODUCER, schema="qaplet-node-endurance-run.v1", status="observed", requested=count, cwd=cwd,
                   driver=ref(prefix + "/scripts/sdk_node_endurance.py", b"driver"),
                   driver_snapshot=ref(cwd + "/run-driver.py", b"driver"),
                   input=ref(cwd + "/input.bin", b"seed"), raw={"stdout": ref(cwd + "/stdout", b"ok")},
                   loader=None if win else ref(supply + "/loaders/loader", b"loader"))
        for key in ("fixture", "host_source", "host_artifact"):
            run[key] = ref(supply + "/endurance/" + key, b"fixture")
        verified = dict(common, status="pass", run=ref(cwd + "/report.json", encode(run)),
                        count=10000 if mode == "mixed" else 2400, measured_ms=3601000)
        lane = dict(PRODUCT, schema="qaplet-m3-ci-lane.v1", status="pass", host=host, scope=lane_name, target=target,
                    ci={"run_id": "123", "run_attempt": "2", "commit": MERGE}, exit_code=0, formal_m3=False,
                    invocations=[{"exit_code": 0}, {"exit_code": 0}], lineage=ref(supply + "/lineage.json", b"{}"),
                    result=ref(lane_root + "/verified.json", encode(verified)))
        if change and lane_name == "full-mixed":
            change(lane, verified, run)
            lane["result"] = ref(lane_root + "/verified.json", encode(verified))
        for name, data in (("lane.json", encode(lane)), ("verified.json", encode(verified)),
                           ("run/report.json", encode(run)), ("run/stdout", b"ok"),
                           ("run/input.bin", b"seed"), ("run/run-driver.py", b"driver")):
            files[lane_name + "/" + name] = data
    return archive(files)


class M3PullReplay(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.output = self.root / "out/m3-replay"
        self.event = self.root / "event.json"
        self.payload = {"number": 35, "repository": REPO, "pull_request": {
            "number": 35, "base": {"repo": REPO, "sha": BASE}, "merge_commit_sha": MERGE,
            "head": {"repo": REPO, "sha": HEAD, "ref": "feature/ci"}}}
        self.event.write_bytes(encode(self.payload) + b"\r\n")
        self.env = dict(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="pull_request", GITHUB_EVENT_PATH=str(self.event),
                        GITHUB_REPOSITORY=REPO["full_name"], GITHUB_REPOSITORY_ID="91", GITHUB_REF="refs/pull/35/merge",
                        GITHUB_SHA=MERGE, GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="2", GITHUB_TOKEN=TOKEN, GH_TOKEN=TOKEN)
        self.compiler = self.root / ".cache/downloads/cosmocc.zip"
        self.compiler.parent.mkdir(parents=True)
        self.compiler.write_bytes(b"compiler")
        contexts = ExitStack()
        self.addCleanup(contexts.close)
        contexts.enter_context(patch.object(replay, "ROOT", self.root))
        lock = contexts.enter_context(patch.object(replay, "InputLock"))
        lock.return_value.component.return_value = {"archive": identity(self.compiler)}
        self.rows, self.zips = [], {}
        for number, role in enumerate(ROLES, 1):
            data = extended(role[8:]) if role.startswith("m3-soak-") else archive({"original": b"fixture"})
            endpoint = f"{API}/artifacts/{number}"
            self.rows.append({"id": number, "name": f"{role}-{MERGE}-2", "expired": False,
                              "url": endpoint, "archive_download_url": endpoint + "/zip",
                              "workflow_run": {"repository_id": 91, "head_repository_id": 91, "id": 123,
                                               "head_sha": HEAD, "head_branch": "feature/ci"}})
            self.set_archive(number, data)
        self.pages = []
        self.downloads = []
        self.reader_return = 0
        self.guest_inputs = ["--actual-64k-manifest", str(self.root / "endurance.json"),
                             "--actual-64k-cases-manifest", str(self.root / "cases.json")]
        self.mode = "extended"
        self.guests = {}
        for lane in set().union(*replay.GUEST_SCOPES.values()):
            folder = self.root / lane
            folder.mkdir()
            report_id = str(uuid.uuid4())
            write_json(folder / "manifest.json", {"lane": lane})
            write_json(folder / "guest.json", {"report_id": report_id})
            self.guests[lane] = dict(report_id=report_id, manifest=identity(folder / "manifest.json"),
                                     guest_report=identity(folder / "guest.json"))

        def selection(scope):
            lanes = {lane: {key: self.guests[lane][key] for key in ("manifest", "guest_report")}
                     for lane in replay.GUEST_SCOPES[scope]}
            return {"lanes": lanes}

        write_json(self.root / "endurance.json", dict(schema_version=1, **selection("actual_64k_endurance")))
        write_json(self.root / "cases.json", {"schema_version": 1, **{
            key: selection(scope) for key, scope in replay.native.ACTUAL_64K_CASE_SCOPES.items()}})
        self.mutate = lambda report: None
        contexts.enter_context(patch.object(replay, "git_read", side_effect=self.git))
        contexts.enter_context(patch.object(replay.provider, "reviewed_object", side_effect=self.merge_object))
        contexts.enter_context(patch.object(replay.urllib.request, "build_opener", side_effect=self.opener))
        self.child = contexts.enter_context(patch.object(replay.subprocess, "run", side_effect=self.reader))

    def set_archive(self, number, data):
        self.zips[number] = data
        self.rows[number - 1].update(size_in_bytes=len(data), digest="sha256:" + hashlib.sha256(data).hexdigest())

    def git(self, root, option, command, *args):
        self.assertNotIn("GITHUB_TOKEN", os.environ)
        self.assertNotIn("GH_TOKEN", os.environ)
        self.assertEqual(option, "--no-replace-objects")
        self.assertEqual((command, *args), ("rev-parse", "HEAD"))
        return MERGE.encode("ascii")

    def merge_object(self, repo, kind, revision, error):
        self.assertNotIn("GITHUB_TOKEN", os.environ)
        self.assertEqual((repo, kind, revision), (self.root, "commit", MERGE))
        return f"tree tree\nparent {BASE}\nparent {HEAD}\n\nmessage".encode("ascii")

    def opener(self, handler):
        def fetch(request, timeout):
            if isinstance(handler, replay.ci_evidence.CheckedRedirect):
                self.assertIsInstance(request, str)
                self.assertTrue(request.startswith(SIGNED))
                number = int(request.removeprefix(SIGNED))
                self.downloads.append(number)
                return io.BytesIO(self.zips[number])
            self.assertEqual(request.get_header("Authorization"), "Bearer " + TOKEN)
            url = request.full_url
            if isinstance(handler, replay.NoRedirect):
                if url == "https://api.github.com/repos/example/project/git/ref/pull/35/merge":
                    return io.BytesIO(self.merge_ref_bytes)
                self.pages.append(url)
                self.assertEqual(url, f"{API}/runs/123/artifacts?per_page={replay.PAGE_SIZE}&page={len(self.pages)}")
                start = (len(self.pages) - 1) * replay.PAGE_SIZE
                return io.BytesIO(encode({"total_count": len(self.rows), "artifacts": self.rows[start:start + replay.PAGE_SIZE]}))
            self.assertIsInstance(handler, replay.ci_evidence.NoReferenceRedirect)
            number = int(url.split("/")[-2])
            self.assertEqual(url, f"{API}/artifacts/{number}/zip")
            with urllib.error.HTTPError(url, 302, "redirect", {"Location": SIGNED + str(number)}, io.BytesIO()) as redirect:
                raise redirect
        return SimpleNamespace(open=fetch)

    def reader(self, argv, **kwargs):
        kwargs["stdout"].write(b"reader output")
        kwargs["stderr"].write(b"reader diagnostics")
        self.assertNotIn("GITHUB_TOKEN", os.environ)
        self.assertFalse({"GITHUB_TOKEN", "GH_TOKEN"} & kwargs["env"].keys())
        self.assertEqual(argv[2], str(self.root / "scripts/evidence_m3_native.py"))
        options = dict(zip(argv[3::2], argv[4::2], strict=True))
        self.assertEqual(options["--source-commit"], MERGE)
        self.assertEqual(options["--toolchain-archive"], str(self.compiler))
        manifest = Path(options["--manifest"])
        selection = read_json(manifest)
        output = Path(options["--output-dir"])
        targets = [{"target": target, "status": "pass"} for target in TARGETS]
        report = {"schema": "qaplet-m3-strict-native-evidence.v1", "status": "pass", "release_ready": False,
                  "product": {**PRODUCT, "toolchain_archive": identity(self.compiler)},
                  "provider": {"status": "verified", "provider": selection, "selection": identity(manifest),
                               "provider_catalog": selection["provider_catalog"],
                               "pull_request_event": selection["pull_request_event"],
                               "artifact_count": len(selection["artifacts"])},
                  "native_evidence": {"status": "replayed", "targets": targets},
                  "native_acceptance": {"status": "pass"},
                  "legacy_continuity": {"status": "pass", "source": MERGE, "targets": targets}}
        if "pull_request_merge_ref" in selection:
            report["provider"]["pull_request_merge_ref"] = selection["pull_request_merge_ref"]
        if "pull_request_previous_merge" in selection:
            report["provider"]["pull_request_previous_merge"] = selection["pull_request_previous_merge"]
        if self.guest_inputs:
            for key, value in zip(self.guest_inputs[::2], self.guest_inputs[1::2]):
                self.assertEqual(options[key], value)
            for scope, names in replay.GUEST_SCOPES.items():
                report[scope] = dict(PRODUCT, provider=selection, status="pass", evidence_verified=True,
                                     execution_mode="emulated-system", native_arm64_slot=False,
                                     lanes={name: dict(self.guests[name]) for name in names})
        if self.mode in ("native", "functional"):
            self.assertNotIn("--local-full-manifest", options)
            if self.mode == "native":
                self.assertNotIn("--actual-64k-manifest", options)
            output.mkdir()
            self.mutate(report)
            write_json(output / "native-evidence.json", report)
            return SimpleNamespace(returncode=self.reader_return)
        supply = output / "m3-ubuntu-supply"
        (supply / "endurance").mkdir(parents=True)
        (supply / "lineage.json").write_bytes(b"{}")
        producer = supply / "endurance/report.json"
        producer.write_bytes(encode(PRODUCER))
        refs = {"handoff": PRODUCER["handoff"], "endurance_producer": identity(producer)}
        handoff = dict(PRODUCT, supplier=PRODUCER["supplier"], archive=PRODUCER["archive"],
                       primary_artifacts=[PRODUCER["cli"]])
        args = SimpleNamespace(local_full_manifest=Path(options["--local-full-manifest"]))
        (self.root / "scripts").mkdir(exist_ok=True)
        (self.root / "scripts/sdk_node_endurance.py").write_bytes(b"driver")
        with patch.object(full, "inspect_run", side_effect=self.inspect_run) as inspect:
            replay.native.replay_local_full(args, report, self.root, supply, refs, handoff)
        self.assertEqual(inspect.call_count, 4, report["linux_windows_full"])
        self.mutate(report)
        write_json(output / "native-evidence.json", report)
        return SimpleNamespace(returncode=self.reader_return)

    def inspect_run(self, path, resolve, **kwargs):
        run = read_json(path)
        self.assertEqual(resolve(run["raw"]["stdout"]["path"]), path.parent / "stdout")
        self.assertEqual(resolve(run["driver_snapshot"]["path"]), path.parent / "run-driver.py")
        supply = self.output / "replay/m3-ubuntu-supply"
        self.assertEqual(resolve(run["handoff"]["path"]), supply / "lineage.json")
        self.assertEqual(resolve(run["producer"]["path"]), supply / "endurance/report.json")
        return dict(status="pass", scope="local", mode=run["mode"], source=MERGE, host=run["host"], run=identity(path),
                    count=10000 if run["mode"] == "mixed" else 2400, measured_ms=3601000)

    def invoke(self, expected, stage, name="m3-replay"):
        self.output = self.root / "out" / name
        stream = io.StringIO()
        argv = ["replay", "--output-dir", str(self.output), "--mode", self.mode, *self.guest_inputs]
        with patch.dict(os.environ, self.env), patch.object(sys, "argv", argv), \
                redirect_stdout(stream):
            code = replay.main()
        receipt = self.output / "receipt.json"
        for value in (stream.getvalue(), receipt.read_text(encoding="utf-8")):
            self.assertNotIn(TOKEN, value)
            self.assertNotIn(SIGNED, value)
        self.assertEqual((code, read_json(receipt)["stage"]), (expected, stage), read_json(receipt))
        status = "blocked" if stage == "actual-64k" else "fail" if expected else "pass"
        self.assertEqual(read_json(receipt)["status"], status)

    def test_ordinary_pr_requires_all_native_originals_and_targets_without_extended(self):
        self.mode, self.guest_inputs = "native", []
        self.rows = self.rows[:16]
        self.invoke(0, "verdict")
        self.assertCountEqual(self.downloads, range(1, 17))
        self.assertFalse((self.output / "extended.json").exists())
        self.assertEqual(read_json(self.output / "receipt.json")["mode"], "native")
        self.mutate = lambda report: report["native_evidence"]["targets"].pop()
        self.pages.clear()
        self.invoke(1, "verdict", "incomplete-target")
        self.pages.clear()
        self.rows.pop()
        self.invoke(1, "catalog", "missing-archive")
        self.assertIn("failure", read_json(self.output / "receipt.json"))
        self.assertEqual(self.child.call_count, 2)

    def test_functional_pr_requires_guests_but_no_long_workloads(self):
        self.mode = "functional"
        self.rows = self.rows[:16]
        self.invoke(0, "verdict")
        self.assertCountEqual(self.downloads, range(1, 17))
        self.assertFalse((self.output / "extended.json").exists())
        self.assertFalse((self.output / "local-full.json").exists())
        self.mutate = lambda report: report.pop("actual_64k_public")
        self.pages.clear()
        self.invoke(1, "verdict", "incomplete-guest")
        self.mutate = lambda report: None
        self.pages.clear()
        self.guest_inputs = []
        self.invoke(1, "actual-64k", "missing-guest")

    def test_native_success_without_supplements_does_not_grant_full_pr_admission(self):
        self.guest_inputs = []
        self.invoke(1, "actual-64k")
        self.assertEqual(set(read_json(self.output / "receipt.json")["pending_required"]), set(replay.GUEST_SCOPES))

    def test_run_actual_requires_real_supplements_before_readback(self):
        self.guest_inputs = ["--run-actual-64k"]
        with patch.object(replay, "run_guests", side_effect=ValueError("missing observer")):
            self.invoke(1, "actual-64k-execution")
        self.child.assert_not_called()

    def test_materialized_support_preserves_receipts_and_binds_local_bytes(self):
        cache = self.root / ".cache/guests"
        originals = cache / "support"
        originals.mkdir(parents=True)
        source = originals / "45-arm64-python.py"
        source.write_bytes(b"locked source")
        bundle = cache / "python/bundle.tar.gz"
        bundle.parent.mkdir()
        bundle.write_bytes(b"locked archive")
        recorded = dict(identity(bundle), path="/original/.cache/guests/python/bundle.tar.gz")
        receipt = originals / "45-arm64-python-v2.json"
        write_json(receipt, dict(source=identity(source), bundle=recorded, packages=[], metadata=[]))
        write_json(originals / "45-arm64-oracle-libraries.json", dict(packages={}, members=[],
                     metadata=dict(index=recorded, release=recorded)))
        previous = identity(receipt)
        output = self.root / "valid"
        output.mkdir()
        result = replay.guest_support(output, cache, originals)
        self.assertEqual(identity(receipt), previous)
        self.assertEqual(read_json(result / receipt.name)["bundle"], identity(bundle))
        bundle.write_bytes(b"edited archive")
        invalid = self.root / "invalid"
        invalid.mkdir()
        with self.assertRaises(ValueError):
            replay.guest_support(invalid, cache, originals)
        self.assertFalse((invalid / "guest-bindings.json").exists())

    def test_current_pr_uses_exact_originals_and_replays_all_four_extended_runs(self):
        self.rows.append({"id": 99, "name": "unrelated"})
        self.rows.append({"id": 100, "name": "unrelated"})
        with patch.object(replay, "PAGE_SIZE", 10):
            self.invoke(0, "verdict")
        self.assertEqual(len(self.pages), 2)
        self.assertCountEqual(self.downloads, range(1, 19))
        self.child.assert_called_once()
        manifest = read_json(self.output / "provider.json")
        self.assertEqual(manifest["ref"], "refs/pull/35/merge")
        self.assertEqual(manifest["source_commit"], MERGE)
        self.assertEqual(manifest["attempt"], 2)
        self.assertEqual(manifest["pull_request_event"], identity(self.output / "pull-request-event.json"))
        self.assertEqual(Path(manifest["pull_request_event"]["path"]).read_bytes(), self.event.read_bytes())
        self.assertEqual(read_json(Path(manifest["provider_catalog"]["path"]))["artifacts"], self.rows)
        self.assertEqual(len(manifest["artifacts"]), 16)
        records = manifest["artifacts"] + read_json(self.output / "extended.json")["artifacts"]
        self.assertCountEqual([item["id"] for item in records], range(1, 19))
        for item in records:
            number = item["id"]
            self.assertEqual(item["name"], f"{ROLES[number - 1]}-{MERGE}-2")
            path = self.output / "archives" / f"{number}-{item['name']}.zip"
            self.assertEqual(item["archive"], identity(path))
            self.assertEqual(path.read_bytes(), self.zips[number])
        self.assertEqual(read_json(self.output / "receipt.json")["native_evidence"],
                         identity(self.output / "replay/native-evidence.json"))

    def test_synchronize_keeps_previous_object_in_both_manifests_and_verdict(self):
        before = "d" * 40
        raw = f"tree {HEAD}\nparent {BASE}\nparent {before}\n\nprevious".encode()
        sha = hashlib.sha1(b"commit %d\0" % len(raw) + raw, usedforsecurity=False).hexdigest()
        self.payload.update(action="synchronize", before=before, after=HEAD)
        self.payload["pull_request"].update(merge_commit_sha=sha, state="open", merged=False,
                                            url="https://api.github.com/repos/example/project/pulls/35")
        self.event.write_bytes(encode(self.payload))
        git = "https://api.github.com/repos/example/project/git"
        self.merge_ref_bytes = encode({"ref": "refs/pull/35/merge", "url": f"{git}/refs/pull/35/merge",
                                       "object": {"type": "commit", "sha": MERGE, "url": f"{git}/commits/{MERGE}"}})

        def capture(output, repository, revision):
            self.assertEqual((repository, revision), ("example/project", sha))
            path = output / "pull-request-previous-merge.commit"
            path.write_bytes(raw)
            return identity(path)

        with patch.object(replay, "previous_merge_original", side_effect=capture) as fetch:
            self.invoke(0, "verdict")
            fetch.assert_called_once()
            for name in ("provider.json", "extended.json"):
                manifest = read_json(self.output / name)
                self.assertEqual(manifest["pull_request_previous_merge"],
                                 identity(self.output / "pull-request-previous-merge.commit"))
                self.assertEqual(manifest["pull_request_merge_ref"], identity(self.output / "pull-request-merge-ref.json"))
            self.mutate = lambda report: report["provider"].pop("pull_request_previous_merge")
            self.pages.clear()
            self.invoke(1, "verdict", "missing-previous")

    def test_unresolved_open_event_preserves_both_originals_and_rejects_moved_ref(self):
        self.payload["action"] = "opened"
        self.payload["pull_request"].update(merge_commit_sha=None, state="open")
        self.event.write_bytes(encode(self.payload))
        git = "https://api.github.com/repos/example/project/git"
        obj = {"type": "commit", "sha": MERGE, "url": f"{git}/commits/{MERGE}"}
        doc = {"ref": "refs/pull/35/merge", "url": f"{git}/refs/pull/35/merge", "object": obj}
        with patch.dict(obj, sha=HEAD, url=f"{git}/commits/{HEAD}"):
            self.merge_ref_bytes = encode(doc)
            self.invoke(1, "identity", "moved")
        self.assertFalse(self.pages)
        self.assertFalse(self.downloads)
        self.merge_ref_bytes = encode(doc) + b"\r\n"
        self.invoke(0, "verdict")
        path = self.output / "pull-request-merge-ref.json"
        self.assertEqual(path.read_bytes(), self.merge_ref_bytes)
        for name in ("provider.json", "extended.json"):
            manifest = read_json(self.output / name)
            self.assertEqual(manifest["pull_request_merge_ref"], identity(path))
            self.assertEqual(manifest["pull_request_event"], identity(self.output / "pull-request-event.json"))
        self.mutate = lambda report: report["provider"].pop("pull_request_merge_ref")
        self.pages.clear()
        self.invoke(1, "verdict", "missing-merge-original")

    def test_rejects_non_pr_fork_wrong_checkout_and_changed_merge_parents_before_network(self):
        pr = self.payload["pull_request"]
        for index, (obj, updates) in enumerate((
            (self.env, {"GITHUB_EVENT_NAME": "push"}), (self.env, {"GITHUB_REF": "refs/heads/feature/ci"}),
            (self.env, {"GITHUB_REPOSITORY_ID": "92"}), (self.env, {"GITHUB_SHA": HEAD}),
            (self.env, {"GITHUB_TOKEN": ""}), (self.env, {"GITHUB_RUN_ATTEMPT": "0"}),
            (self.payload, {"event": "push"}), (self.payload, {"run_attempt": 1}),
            (self.payload, {"attempt": "2"}),
            (pr["head"], {"repo": {"id": 91, "full_name": "fork/project"}}),
            (pr["base"], {"sha": HEAD}), (pr["head"], {"sha": BASE}), (pr, {"merge_commit_sha": BASE}),
        )):
            with self.subTest(case=index), patch.dict(obj, updates):
                self.event.write_bytes(encode(self.payload))
                self.invoke(1, "identity", f"bad-pr-{index}")
        self.assertFalse(self.pages)
        self.child.assert_not_called()

    def test_rejects_bad_lock_before_api(self):
        self.compiler.write_bytes(b"changed")
        self.invoke(1, "toolchain")
        self.assertFalse(self.pages)

    def test_provider_identity_does_not_fall_back_to_other_attempts_or_download_urls(self):
        row = self.rows[-1]
        run = row["workflow_run"]
        for index, (obj, updates) in enumerate((
            (row, {"name": row["name"][:-1] + "1"}), (row, {"name": self.rows[0]["name"]}),
            (row, {"id": 1}), (row, {"id": True}), (row, {"expired": True}), (row, {"digest": ""}),
            (row, {"size_in_bytes": 0}), (row, {"archive_download_url": SIGNED}), (row, {"url": SIGNED}),
            (run, {"id": 999}), (run, {"head_sha": MERGE}), (run, {"head_repository_id": 92}),
            (run, {"event": "push"}), (row, {"attempt": 1}), (run, {"head_branch": "another"}), (run, {"run_attempt": 1}),
        )):
            with self.subTest(case=index), patch.dict(obj, updates):
                self.pages.clear()
                self.invoke(1, "catalog", f"bad-provider-{index}")
        self.assertFalse(self.downloads)
        self.child.assert_not_called()

    def test_partial_oversized_or_duplicate_catalog_is_rejected(self):
        for index, data in enumerate((
            encode({"total_count": 19, "artifacts": self.rows}),
            encode({"total_count": 1001, "artifacts": []}),
            b'{"total_count":1,"total_count":0,"artifacts":[]}',
            b"x" * 8193,
        )):
            with self.subTest(case=index), patch.object(replay, "MAX_JSON", 8192), \
                    patch.object(replay.urllib.request, "build_opener", return_value=SimpleNamespace(
                        open=lambda *args, **kwargs: io.BytesIO(data))):
                self.invoke(1, "catalog", f"catalog-{index}")
        self.assertFalse(self.downloads)
        self.child.assert_not_called()

    def test_download_digest_and_length_are_mandatory(self):
        for index, change in enumerate(({"digest": "sha256:" + "0" * 64}, {"size_in_bytes": 1})):
            with self.subTest(case=index), patch.dict(self.rows[0], change):
                self.pages.clear()
                self.invoke(1, "download", f"bad-zip-{index}")
        self.child.assert_not_called()

    def test_network_error_does_not_disclose_credentials_or_download_reference(self):
        with patch.object(replay.urllib.request, "build_opener", side_effect=OSError(TOKEN + SIGNED)):
            self.invoke(1, "catalog")
        self.child.assert_not_called()

    def test_corrupt_extended_original_or_wrong_attempt_blocks_reader(self):
        for index, data in enumerate((
            b"broken zip", archive({"soak/lane.json": b"{}"}),
            extended("win-x64", lambda lane, verified, run: lane["ci"].update(run_attempt="1")),
            extended("win-x64", lambda lane, verified, run: lane.update(status="fail")),
            extended("win-x64", lambda lane, verified, run: run.update(requested=100)),
            extended("win-x64", lambda lane, verified, run: verified.update(status="invalid")),
            extended("win-x64", lambda lane, verified, run: verified.update(count=9999)),
            extended("win-x64", lambda lane, verified, run: verified.pop("count")),
            extended("linux-x64"),
        )):
            with self.subTest(case=index):
                self.pages.clear()
                self.set_archive(18, data)
                self.invoke(1, "extended", f"extended-{index}")
        self.child.assert_not_called()

    def test_nonzero_reader_exit_overrules_passing_json(self):
        self.reader_return = 1
        self.invoke(1, "reader")
        self.child.assert_called_once()
        self.assertEqual((self.output / "reader.stdout.log").read_bytes(), b"reader output")
        self.assertEqual((self.output / "reader.stderr.log").read_bytes(), b"reader diagnostics")

    def test_zero_reader_exit_cannot_hide_incomplete_or_unrelated_results(self):
        for index, mutate in enumerate((
            lambda report: report.update(status="incomplete"),
            lambda report: report["product"].update(source=HEAD),
            lambda report: report["provider"]["provider"].update(attempt=1),
            lambda report: report["provider"].pop("pull_request_event"),
            lambda report: report["native_acceptance"].update(status="incomplete"),
            lambda report: report["native_evidence"]["targets"].pop(),
            lambda report: report["legacy_continuity"].update(status="invalid"),
            lambda report: report["linux_windows_full"].update(status="not_evaluated"),
            lambda report: report["linux_windows_full"]["workloads"].pop(),
            lambda report: report["linux_windows_full"]["workloads"].append(dict(report["linux_windows_full"]["workloads"][0], run=None)),
            lambda report: report["linux_windows_full"]["workloads"][0].update(status="fail"),
            lambda report: report["linux_windows_full"]["workloads"][1].update(count=1),
            lambda report: report["linux_windows_full"]["workloads"][1].update(measured_ms=100),
            lambda report: report.pop("actual_64k_endurance"),
            lambda report: report["actual_64k_public"].update(status="not_evaluated"),
            lambda report: report["actual_64k_differential"].update(evidence_verified=False),
            lambda report: report["actual_64k_platform"]["lanes"].pop("tty"),
            lambda report: report["actual_64k_platform"].update(source=HEAD),
            lambda report: report["actual_64k_public"]["lanes"]["public"].update(guest_report="another"),
            lambda report: report["actual_64k_platform"]["lanes"]["tty"].update(report_id=str(uuid.uuid4())),
            lambda report: report["actual_64k_endurance"]["lanes"]["mixed"].update(manifest=self.guests["tty"]["manifest"]),
            lambda report: report["actual_64k_differential"]["lanes"]["signed-node"].update(guest_report="other"),
            lambda report: (self.root / "tty/guest.json").write_bytes(b"changed"),
        )):
            with self.subTest(case=index):
                self.pages.clear()
                self.mutate = mutate
                self.invoke(1, "verdict", f"verdict-{index}")
        self.assertEqual(self.child.call_count, index + 1)

    def test_existing_output_and_non_out_paths_are_preserved(self):
        self.output.mkdir(parents=True)
        prior = self.output / "receipt.json"
        prior.write_bytes(b"original")
        for path in (self.output, self.root / "out", self.root / "other"):
            with self.subTest(path=path), patch.dict(os.environ, self.env), \
                    patch.object(sys, "argv", ["replay", "--output-dir", str(path)]), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                replay.main()
        self.assertEqual(prior.read_bytes(), b"original")
        self.assertFalse(self.pages)


if __name__ == "__main__":
    unittest.main()
