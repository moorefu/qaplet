# SPDX-License-Identifier: MIT
"""Qualification and release replay the original page-specific evidence."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from build_ape import BuildError
from core_gate import unique
from qualification_guest import delta_commands
import verification_qualification as reader


class PageDeltaReadback(unittest.TestCase):
    def test_negative_replay_requires_complete_receipts_from_this_attempt(self):
        from verification_evidence import ProducerManifest, check_negatives
        from verification_negative import execute
        from verification_plan import build_semantic_plan
        from verification_producer import build

        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="integration"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "hosted/negative"
            supply = root / "portable_supply"
            for name in ("loaders/helpers.json", "loaders/ape-x86_64.elf", "sdk/build.json",
                         "sdk/artifacts/qaplet-host.com"):
                path = supply / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"{}")
            build(plan, supply, scan=True)
            manifest = ProducerManifest(supply / "manifest.json", plan["source"]["commit"], plan["plan_id"])
            (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            summary = execute(root / "plan.json", manifest.path, folder)
            (folder / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
            check_negatives(root, plan, manifest)
            for case in summary["cases"]:
                path = Path(case["receipt"])
                original = path.read_bytes()
                row = json.loads(original)
                other = dict(row["artifact_lineage"], origin=dict(plan["source"], attempt="other"))
                for bad, reason in ((dict(status=row["status"]), "schema version"),
                                    (dict(row, artifact_lineage=other), "identity differs"),
                                    (dict(row, conclusion="wrong"), "Expected")):
                    path.write_text(json.dumps(bad), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, reason):
                        check_negatives(root, plan, manifest)
                path.write_bytes(original)

    def test_variant_receipts_are_distinct_and_bound_to_complete_attempt(self):
        from verification_evidence import variant_receipt, check_variants
        from verification_plan import build_semantic_plan
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        digest = "ab" * 32
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder, report, contract in (("pages", "readback", "qualification.page_coverage"),
                                              ("isolated", "offline", "qualification.windows_trial")):
                directory = root / folder
                directory.mkdir()
                (directory / (report + ".json")).write_text(json.dumps(
                    dict(status="pass", consumed_artifact_digest="cd" * 32)), encoding="utf-8")
                receipt = variant_receipt(plan, contract, directory, digest)
                (directory / "variant.json").write_text(json.dumps(receipt), encoding="utf-8")
            check_variants(plan, root, digest)
            page = root / "pages/variant.json"
            original = json.loads(page.read_bytes())
            page.unlink()
            with self.assertRaises(ValueError):
                check_variants(plan, root, digest)
            for change in [receipt, dict(execution_mode="native"), dict(page_size=4096), dict(input_digest=digest[::-1]),
                           dict(source=dict(plan["source"], attempt="other")), dict(workload_id="feedback_short")]:
                page.write_text(json.dumps(dict(original, **change)), encoding="utf-8")
                with self.assertRaises(ValueError):
                    check_variants(plan, root, digest)
            page.write_text(json.dumps(original), encoding="utf-8")
            (root / "pages/copy").mkdir()
            (root / "pages/copy/variant.json").write_bytes(page.read_bytes())
            with self.assertRaises(ValueError):
                check_variants(plan, root, digest)

    def test_qemu_warm_rejects_corrupt_package_before_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            package = root / ".cache/guest-raw/tools/qemu-system-arm_6.2+dfsg-2ubuntu6.32_amd64.deb"
            package.parent.mkdir(parents=True)
            package.write_bytes(b"incorrect")
            with patch("subprocess.run") as run, self.assertRaisesRegex(ValueError, "Locked source mismatch"):
                reader.prepare_qemu(root, fetch=True, warm=True)
            run.assert_not_called()

    def test_page_base_cannot_mix_kernel_or_legacy_metadata(self):
        from evidence_m3_actual64k import checked_base

        binding = dict(key="ab" * 32, kernel=dict(path="base/Image"), compressed_kernel="compressed", config="config")
        guest = dict(base_cache=dict(legacy=False, hit=True, directory="base"), qemu=dict(binding, base=binding))
        with patch("arm64_guest.verify_base", return_value=(binding, b"original")):
            self.assertEqual(checked_base(Path("."), guest), b"original")
            for field in ("kernel", "config", "compressed_kernel", "base"):
                with self.assertRaisesRegex(ValueError, "base or kernel"):
                    checked_base(Path("."), dict(guest, qemu=dict(guest["qemu"], **{field: "different"})))
            with self.assertRaisesRegex(ValueError, "base or kernel"):
                checked_base(Path("."), dict(guest, base_cache=dict(legacy=True)))

    def test_deep_probe_cannot_choose_its_own_expected_values(self):
        values = {"environment": 65536, "pthread-tls": 0, "allocation": 0, "unaligned-munmap-rejected": 22,
                  "mmap-mprotect-munmap": 0, "zero-map-rejected": 22, "unaligned-map-rejected": -1,
                  "unaligned-file-map-rejected": 22, "filesystem-cleanup": 0, "zip-resource-pages": 0,
                  "zip-resource-bounds": 0, "zip-missing-rejected": 2}

        def replay(rows, error=1):
            return reader.check_page_observations(b"\n".join(json.dumps(dict(
                case_id="pages64k." + name, status="pass", actual=value, expected=value,
                observed_errno=error)).encode() for name, value in rows))

        rows = list(values.items())
        self.assertEqual(len(replay(rows)), 12)
        self.assertEqual(replay(rows), replay(rows, 22))
        for invalid in (rows[:-1], rows + rows[:1], [("environment", 4096), *rows[1:]],
                        [*rows[:-1], ("zip-missing-rejected", 0)]):
            with self.assertRaises(ValueError):
                replay(invalid)
        with self.assertRaisesRegex(ValueError, "map refusal"):
            replay(rows, 0)

    def test_backpressure_requires_a_real_page_drain_and_cleanup(self):
        actual = dict(filled=1048576, drained=65536, requested=131072, write=65536, errno=11,
                      partial_write=True, raw_bytes_match=True, would_block=True, all_closed=True)

        def replay(**changes):
            raw = json.dumps(dict(case_id="pipe.backpressure", status="pass", actual=dict(actual, **changes)))
            reader.check_page_pipe(raw.encode(), dict(started_at="start", finished_at="end", exit_code=0))

        replay()
        for change in (dict(drained=4096), dict(write=131072), dict(errno=0),
                       dict(raw_bytes_match=False), dict(all_closed=False)):
            with self.assertRaises((ValueError, BuildError)):
                replay(**change)

    def test_native_64k_cannot_pass_on_job_success_alone(self):
        from verification_evidence import _check_page_variant

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            startup = root / "results/linux-arm64/_executions/runtime_startup.json"
            startup.parent.mkdir(parents=True)
            startup.write_text(json.dumps(dict(host=dict(os="Linux", execution_arch="aarch64",
                                                         execution_mode="native", page_size=65536))), encoding="utf-8")
            jobs = {"variant-consumers": dict(result="success")}
            with patch("verification_evidence.ProducerManifest") as manifest:
                jobs["producer"] = dict(outputs=dict(manifest=manifest.return_value.file_sha))
                plan = dict(source=dict(commit="abc"), plan_id="plan", page_size=4096)
                for result in ("failure", "cancelled", "skipped"):
                    with self.subTest(result=result), self.assertRaises(ValueError):
                        _check_page_variant(plan, root, {**jobs, "variant-consumers": dict(result=result)})
                with self.assertRaises(ValueError):
                    _check_page_variant(plan, root, {**jobs, "producer": dict(outputs=dict(manifest="other"))})
                for operation in (_check_page_variant, reader.check_pages):
                    with self.assertRaisesRegex(FileNotFoundError, "pages64k.json"):
                        operation(plan, root, jobs)
                (root / "pages/native").mkdir(parents=True)
                (root / "pages/native/pages64k.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(FileNotFoundError, "guest.json"):
                    _check_page_variant(plan, root, jobs)

    def test_native_fixtures_cannot_change_user_stdin_or_result(self):
        from unittest.mock import Mock
        from workflow_support import identity

        supply = Mock(file_sha="manifest")
        runs = [dict(fixture=name, sha256=identity(reader.ROOT / "tests/fixtures" / name)["sha256"], side=side,
                     args=args, uid=65534, exit_code=0, stdin=stdin, stdout="", stderr="", sidecar=expected)
                for name, (stdin, args, expected) in reader.linux_fixtures().items() for side in ("product", "oracle")]
        self.assertEqual((len(runs), len(runs[0]["stdin"])), (8, 19))
        self.assertEqual(runs[2]["args"], ["async-destroy", "result.json"])
        plan = dict(plan_id="plan")
        report = dict(plan, producer_manifest="manifest", inputs=[dict(path=p) for p in reader.fixture_inputs()],
                      runs=runs)
        reader.verify_fixtures(report, plan, supply)
        for index, change in ((0, dict(stdin="one")), (2, dict(sidecar="[]")), (4, dict(uid=0)),
                              (5, dict(exit_code=1)), (6, dict(uid=1000)), (6, dict(sidecar="")), (7, dict(stderr="failure"))):
            altered = runs.copy()
            altered[index] = dict(runs[index], **change)
            with self.assertRaisesRegex(ValueError, "unprivileged filesystem"):
                reader.verify_fixtures(dict(report, runs=altered), plan, supply)

    def test_incomplete_or_expanded_catalog_rejected(self):
        commands = unique(delta_commands())
        for name in commands:
            altered = {key: row for key, row in commands.items() if key != name}
            with self.assertRaisesRegex(ValueError, "page delta commands"):
                reader.check_delta_outputs(altered, altered, None)
        expanded = dict(commands, unrelated={})
        with self.assertRaisesRegex(ValueError, "page delta commands"):
            reader.check_delta_outputs(expanded, expanded, None)


    def test_sdk_provider_identity_is_unique_and_attempt_scoped(self):
        source = dict(commit="a" * 40, head="b" * 40, run_id="2", attempt="3")
        row = dict(id=7, name="m3-ubuntu-sdk-" + source["commit"] + "-3", size_in_bytes=123,
                   digest="sha256:" + "c" * 64, expired=False, workflow_run=dict(head_sha=source["head"], id=2))
        self.assertEqual(reader.sdk_archive(source, [row]),
                         dict(id=7, name=row["name"], size_bytes=123, sha256="c" * 64))
        for rows in ([], [row, row], [dict(row, name=row["name"][:-1] + "2")],
                     [dict(row, digest="")], [dict(row, size_in_bytes=0)], [dict(row, expired=True)],
                     [dict(row, workflow_run=dict(head_sha=source["commit"], id=2))]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                reader.sdk_archive(source, rows)

    def test_release_needs_original_64k_files_for_the_actual_native_gap(self):
        from verification_evidence import replay_pages
        import hashlib

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            startup = root / "results/linux-arm64/_executions/runtime_startup.json"
            startup.parent.mkdir(parents=True)
            startup.write_text(json.dumps(dict(host=dict(os="Linux", execution_arch="aarch64",
                                                         execution_mode="native", page_size=4096))), encoding="utf-8")
            plan = dict(page_size=65536)
            with self.assertRaisesRegex(ValueError, "complementary page"):
                replay_pages(plan, root, None, "")
            with self.assertRaisesRegex(FileNotFoundError, "readback.json"):
                replay_pages(plan, root, None, "a" * 64)
            (root / "pages").mkdir()
            (root / "pages/readback.json").write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "Changed page-size"):
                replay_pages(plan, root, None, hashlib.sha256(b"changed").hexdigest())
            for size in (4096, 65536):
                host = dict(os="Linux", execution_arch="aarch64", execution_mode="native", page_size=size)
                startup.write_text(json.dumps(dict(host=host)), encoding="utf-8")
                with self.subTest(native=size), self.assertRaisesRegex(ValueError, "complementary page"):
                    replay_pages(dict(page_size=size), root, None, "a" * 64 if size == 4096 else "")
