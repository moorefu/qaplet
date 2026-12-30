# SPDX-License-Identifier: MIT
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import preview_tag as preview
from verification_runner import _compat_context, report_status


class PreviewTag(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ, {"GITHUB_ACTIONS": "false", "QAPLET_PREVIEW_PIN": "a"*64})
        self.addCleanup(env.stop)
        env.start()
        self.plan = dict(plan_id="x", gate_scope="release", verification_level="release",
                         source=dict(event="push", ref="refs/tags/v0.3.0-alpha.3", repository=preview.REPOSITORY,
                                     commit="a"*40, head="a"*40, inputs="b"*64, workflow="c"*64, tree="d"*40))

    def test_channels_and_historical_scope_are_disjoint(self):
        for suffix, route in (("alpha.2", "preview"), ("beta.1", "preview"),
                              ("rc.1", "rc_rehearsal"), ("rc.0", "unsupported")):
            self.assertEqual(preview.route("refs/tags/v1.0.0-" + suffix), route)
        self.assertEqual(preview.route("refs/tags/v1.0.0"), "stable")
        for invalid in ("v01.0.0", "v0.03.0-beta.1", "v0.3.00-rc.1", "v1.0.0-alpha.01", "v1.0.0-beta.1+extra"):
            self.assertEqual(preview.route("refs/tags/" + invalid), "unsupported")
        self.assertEqual(preview.route("refs/heads/v1.0.0-alpha.1"), "unsupported")
        with self.assertRaisesRegex(ValueError, "local replay"):
            preview.live_context(self.plan, "linux-x64")
        for tag in ("v1.0.0-rc.1", "v1.0.0"):
            with self.assertRaisesRegex(ValueError, "separate admission"):
                preview.live_context(dict(self.plan, source=dict(ref="refs/tags/" + tag)), "linux-x64")
        report = dict(status="observed", route="historical_replay", historical_gate="fail")
        self.assertNotEqual(report_status(report, 0, "packaging.release_manifest")[0], "pass")

    def test_dispatch_origin_for_five_host_preview(self):
        from verification_plan import build_semantic_plan

        release, product, base = "a"*40, "b"*40, "c"*40
        m = dict(release_commit=release, product_source_commit=product, qualified_merge_commit=release)
        request = dict(event="workflow_dispatch", delivery_intent="qualification", ref="refs/heads/main",
                       commit=release, platform_scope="all", run_context=dict(tree="f"*40, GITHUB_RUN_ID="3",
                       GITHUB_RUN_ATTEMPT="2", GITHUB_REPOSITORY=preview.REPOSITORY))
        plan = build_semantic_plan(request)
        src = plan["source"]
        facts = dict(src, base=base)
        job = dict(name="workflow_dispatch evidence", run_id=3, run_attempt=2, head_sha=release, conclusion="success")
        run = dict(event=src["event"], head_branch="main", head_sha=release, id=3, run_attempt=2, status="completed",
                   repository=dict(full_name=preview.REPOSITORY, id=1440808250), path=".github/workflows/ci.yml",
                   workflow_id=463757936, conclusion="success")

        def check(p=plan, record=run, manifest=m, j=job, qualifier=True):
            source = p["source"]
            gate = dict(source=source, plan_id=p["plan_id"])
            replay = dict(gate, commit=source["commit"])
            return preview.run_origin(manifest, qualifier, facts, source, p, gate, replay, record,
                                      dict(total_count=1, jobs=[j]))

        self.assertEqual(check(), release)
        for scope in ("darwin", "darwin-x64", "darwin-arm64", "product"):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                check(build_semantic_plan(dict(request, platform_scope=scope)))
        for change in (dict(head=product), dict(base=base), dict(ref="refs/heads/other"),
                       dict(commit=product), dict(workflow="0"*64), dict(event="pull_request")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(dict(plan, source=dict(src, **change)))
        for wrong in (dict(plan, targets=plan["targets"][:-1]),
                      {k: v for k, v in plan.items() if k != "platform_scope"}):
            with self.assertRaises(ValueError):
                check(wrong)
        for change in (dict(head_branch="other"), dict(head_sha=product), dict(event="pull_request"),
                       dict(run_attempt=1), dict(conclusion="failure")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(record=dict(run, **change))
        for change in (dict(name="build"), dict(head_sha=product), dict(run_attempt=1), dict(conclusion="failure")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(j=dict(job, **change))
        with self.assertRaises(ValueError):
            check(manifest=dict(m, qualified_merge_commit=product))
        with self.assertRaises(ValueError):
            check(qualifier=False)
        self.assertEqual(check(dict(plan, source=dict(src, event="push", base=base)), dict(run, event="push"),
                               j=dict(job, name="push evidence"), qualifier=False), release)
        prior = {k: v for k, v in plan.items() if k != "platform_scope"}
        qualified = "d"*40
        legacy = dict(m, qualified_merge_commit=qualified)
        pr = dict(prior, source=dict(src, event="pull_request", base=base, head=product,
                                     commit=qualified, ref="refs/pull/3/merge"))
        pr_run = dict(run, event="pull_request", head_branch="product", head_sha=product)
        build = dict(job, name="build", head_sha=product)
        # The archived Alpha.3 verifier predates platform selection.
        with patch("verification_catalog.validate_platforms", side_effect=AssertionError):
            self.assertEqual(check(pr, pr_run, legacy, build), product)
        for wrong in (dict(pr, platform_scope="all"), dict(pr, source=dict(pr["source"], ref="refs/heads/main"))):
            with self.assertRaises(ValueError):
                check(wrong, pr_run, legacy, build)
        with self.assertRaises(ValueError):
            check(dict(pr, source=dict(pr["source"], commit=release)), pr_run, m, build)

    def test_offline_programs_require_all_combined_images(self):
        import ci_network

        offline = {"qaplet-one.com": "a"*64}
        for name in ci_network.APPS:
            for ext in (".com", ".qjb"):
                offline[name + ext] = preview.sha((name + ext).encode())
        kit = {"combined/" + name: digest for name, digest in offline.items()}
        preview.check_offline_programs(kit, offline)
        for name in offline:
            for wrong in (dict(offline, **{name: "0"*64}), {k: v for k, v in offline.items() if k != name}):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    preview.check_offline_programs(kit, wrong)

    def test_main_decisions_require_exact_matrix(self):
        from verification_plan import build_semantic_plan, matrix

        plan = build_semantic_plan(dict(event="push", ref="refs/heads/main", delivery_intent="integration",
                                        changed_paths=["src/modules.c"]))
        rows = [dict(target=row["target"], contract_id=cid, required=True, gate_scope="core",
                     status="pass", scope_status="pass")
                for row in matrix(plan)["include"] for cid in row["contracts"]]
        gate = dict(plan_id=plan["plan_id"], schema_version=plan["schema_version"], gate_scope="core",
                    conclusion="verification_gate", release_ready=False, verification_level=plan["verification_level"],
                    classification_counts={}, required_failures=[], optional_failures=[], qualification_failures=[],
                    release_failures=[], not_implemented=[], decisions=rows, required=rows, required_pass=len(rows))
        self.assertEqual(len(preview.main_receipts(plan, gate)), len(rows))
        for change in (dict(decisions=rows[:-1]), dict(decisions=rows[:-1]+rows[:1]),
                       dict(required=rows[:-1], required_pass=len(rows)-1),
                       dict(decisions=[dict(rows[0], required=False)] + rows[1:]),
                       dict(decisions=[dict(rows[0], target="darwin-x64")] + rows[1:])):
            with self.assertRaises(ValueError):
                preview.main_receipts(plan, dict(gate, **change))
        with self.assertRaises(ValueError):
            preview.main_receipts(dict(plan, change_scope=["docs"]), gate)

    def test_beta_packaging_choice_precedes_build(self):
        policy = ROOT / 'scripts/catalog/preview-packaging.json'
        from unittest.mock import call
        from version import tag
        self.assertEqual(set(json.loads(policy.read_bytes())), {"include_toolbox"})
        version = (ROOT / 'VERSION').read_bytes()
        commit = 'a'*40
        path = commit + ':scripts/catalog/preview-packaging.json'
        for choice in (False, True):
            raw = json.dumps(dict(include_toolbox=choice)).encode()
            pin = preview.sha(raw)
            m = dict(release_version=tag(), release_commit=commit,
                     build_recipe={'packaging_sha256': pin}, include_toolbox=choice)
            a = dict(release_version=tag(), packaging_sha256=pin, include_toolbox=choice)
            inputs = {commit + ':VERSION': version, path: raw}
            with patch.object(preview, 'git', side_effect=lambda _, key: inputs[key]) as show:
                preview.packaging_policy(m, a)
                self.assertEqual(show.call_args_list, [call('show', commit + ':VERSION'), call('show', path)])
                with self.assertRaisesRegex(ValueError, 'VERSION'):
                    preview.packaging_policy(m, dict(a, release_version='v1.2.3-beta.1'))
                for invalid in (b'1.2.3-beta.1\n', b'0.03.0-beta.1\n', version + b'\n', b'v' + version, b' ' + version):
                    with patch.dict(inputs, {commit + ':VERSION': invalid}), self.assertRaises(ValueError):
                        preview.packaging_policy(m, a)
                duplicate = json.dumps(dict(include_toolbox=choice, release_version=tag())).encode()
                digest = preview.sha(duplicate)
                with patch.dict(inputs, {path: duplicate}), self.assertRaisesRegex(ValueError, 'packaging policy'):
                    preview.packaging_policy(dict(m, build_recipe=dict(packaging_sha256=digest)),
                                             dict(a, packaging_sha256=digest))
                with self.assertRaises(ValueError):
                    preview.packaging_policy(dict(m, include_toolbox=not choice), dict(a, include_toolbox=not choice))
                with self.assertRaises(ValueError):
                    preview.packaging_policy(m, dict(a, packaging_sha256='f'*64))
                with self.assertRaises(ValueError):
                    preview.packaging_policy(dict(m, build_recipe=dict(packaging_sha256='f'*64)), a)

    def test_gui_input_bound_to_application_and_bytes(self):
        names = {'desktop': 'qaplet', 'starter': 'desktop-starter', 'toolbox': 'toolbox', 'data-explorer': 'data-explorer'}
        gui = {k: dict(application=k, attachment=f'{v}-0.3.0-beta.1.zip', sha256=preview.sha(k.encode()))
               for k, v in names.items()}
        hashes = {x['attachment']: x['sha256'] for x in gui.values()}
        m = dict(release_version='v0.3.0-beta.1', release_commit='a'*40, attachments=hashes)
        a = dict(external_windows_gui=gui, publication_inputs={k: dict(sha256=v) for k, v in hashes.items()})
        preview.gui_inputs(m, a)
        for wrong in (gui['toolbox'], dict(gui['starter'], sha256='1'*64), dict(gui['starter'], application='desktop')):
            with self.assertRaises(ValueError):
                preview.gui_inputs(m, dict(a, external_windows_gui=dict(gui, starter=wrong)))

    def test_frozen_set_rejects_additional_internal_files(self):
        m = dict(release_version='v0.3.0-beta.1', include_toolbox=False, sdk_version='0.3.0-beta.1')
        a = dict(m, publication_inputs={'data-explorer-0.3.0-beta.1.zip': {}},
                 external_windows_gui={'desktop': {}, 'starter': {}, 'data-explorer': {}})
        expected = ('qaplet-0.3.0-beta.1.zip', 'desktop-starter-0.3.0-beta.1.zip', 'README.md', 'SBOM.json',
                    'SOURCES.json', 'THIRD-PARTY-NOTICES.md', 'npm-compatibility.csv', 'CHANGELOG.md',
                    'RELEASE-NOTES.md', 'qaplet-sdk-0.3.0-beta.1.zip', 'data-explorer-0.3.0-beta.1.zip')
        for stray in ('old.zip', 'SHA256SUMS'):
            with self.assertRaisesRegex(ValueError, 'wrong frozen inventory'):
                preview.inventory(dict(m, attachments=dict.fromkeys((*expected, stray), 'a'*64)), a, self.root)

    def test_pinned_network_version_and_historical_alpha_are_distinct(self):
        import ci_network as network
        alpha = 'qaplet 0.3.0-alpha.3 (Embed SDK ABI 1)'
        for profile in ('combined', 'network'):
            result = dict(exit=0, output=alpha)
            network.check_record(profile, 'version', result, version=alpha)
            with self.assertRaisesRegex(ValueError, 'Unexpected version'):
                network.check_record(profile, 'version', dict(result, output=network.VERSION), version=alpha)
            with self.assertRaisesRegex(ValueError, 'Unexpected version'):
                network.check_record(profile, 'version', result)

    def test_same_version_network_only_and_unqualified_cli_are_refused(self):
        files = {'combined/qaplet-one.com': 'a' * 64, 'network/qaplet-one.com': 'b' * 64}
        approved = {'qaplet.com': 'a' * 64}
        preview.check_combined_cli(files, approved)
        for digest in ('b' * 64, 'c' * 64):
            with self.assertRaisesRegex(ValueError, r'Network \+ Installer'):
                preview.check_combined_cli(files, {'qaplet.com': digest})
        with self.assertRaises(ValueError):
            preview.check_combined_cli({**files, 'network/qaplet-one.com': 'a' * 64}, approved)

    def test_command_matches_original_record_and_consumer_paths(self):
        from verification_evidence import _preview_command
        path = self.root / 'packaging_release_manifest.json'
        saved = path.with_suffix('.command.json')
        for target, sep in [('linux-x64', '/'), ('win-x64', chr(92))]:
            cmd = ['python', 'scripts/preview_tag.py', 'verify', '--plan', 'out/verification/plan.json',
                   '--target', target, '--report', f'out/verification/results/{target}/_executions/{path.name}']
            cmd = [item.replace('/', sep) for item in cmd]
            self.assertFalse(_preview_command(cmd, target, path))
            saved.write_text(json.dumps(cmd), encoding='utf-8')
            self.assertTrue(_preview_command(cmd, target, path))
            for pos in (0, 1, 4, 8):
                wrong = cmd.copy()
                wrong[pos] = ('foreign/' + cmd[pos]) if pos < 2 else cmd[pos].replace('verification', 'foreign')
                self.assertFalse(_preview_command(wrong, target, path))
                saved.write_text(json.dumps(wrong), encoding='utf-8')
                self.assertFalse(_preview_command(wrong, target, path))
                self.assertFalse(_preview_command(cmd, target, path))
            if target == 'linux-x64':
                for pos in (1, 4, 8):
                    wrong = cmd.copy()
                    wrong[pos] = wrong[pos].replace('/', chr(92))
                    saved.write_text(json.dumps(wrong), encoding='utf-8')
                    self.assertFalse(_preview_command(wrong, target, path))
            saved.unlink()


    def test_preview_product_profile_and_compiler_flags_are_independent(self):
        from verification_product import PROFILE as build_flags

        version = "1.2.3-beta.1"
        ref = "v" + version
        head, product, base = "a"*40, "b"*40, "c"*40
        locks = {name: name.encode() for name in ("toolchains/qaplet.lock.json",
                                                  "toolchains/cosmocc.lock.json",
                                                  "third_party/quickjs/source.lock.json")}
        digests = {key: preview.sha(data) for key, data in locks.items()}
        facts = dict(base=base, tree="d"*40, inputs=digests["toolchains/qaplet.lock.json"], workflow="e"*64)
        plan = dict(self.plan, source=dict(self.plan["source"], **facts, ref="refs/tags/" + ref))
        policy = b'{"include_toolbox": false}'
        pin = preview.sha(policy)
        (self.root / "VERSION").write_bytes(version.encode())
        source = {head + ":" + path: body for path, body in locks.items()}
        source[head + ":VERSION"] = version.encode()
        source[head + ":scripts/catalog/preview-packaging.json"] = policy
        builder = self.root / "builder.py"
        builder.write_bytes(b"# fixture")
        recipe = dict(builder=preview.file_digest(builder), packaging_sha256=pin,
                      command=["python3", "-B", "scripts/qjb_preview.py", "build", *build_flags, "-o", "OUT"],
                      input_summary=dict(toolchain_lock_digest=facts["inputs"], toolchain_archive_digest="f"*64))
        common = dict(release_version=ref, release_channel="preview", release_commit=head,
                      qualified_merge_commit=head, product_source_commit=product, source_tree=facts["tree"],
                      product_profile="Network + Installer", sdk_version=version, sdk_profile="default",
                      sdk_abi=1, sdk_sha256="0"*64, artifact_sha256="1"*64, qualification_run_id=7,
                      qualification_attempt=1, include_toolbox=False, release_ready=False)
        gui = {}
        files = {}
        for index, (app, prefix) in enumerate((("desktop", "qaplet"), ("starter", "desktop-starter"),
                                               ("data-explorer", "data-explorer")), 1):
            name = f"{prefix}-{version}.zip"
            files[name] = str(index)*64
            gui[app] = dict(application=app, attachment=name, sha256=files[name], frames=["4"*64, "5"*64])
        approval = dict(common, external_windows_gui=gui, kind="independent-preview-admission",
                        status="PREVIEW_ADMISSION_PASSED", preview_ready=True, windows_gui_status="pass",
                        sdk_public=False, ordered_parents=[base, product], packaging_sha256=pin,
                        publication_inputs={n: dict(sha256=h) for n, h in files.items()})
        manifest = dict(common, parents=[base, product], dependency_locks=digests, attachments=files,
                        toolchain_identity={"cosmocc": {"archive": {"sha256": "f"*64}}}, build_recipe=recipe)

        def git(*args):
            if args == ("tag", "--list", ref):
                return b""
            if args == ("rev-parse", "HEAD"):
                return head.encode()
            self.assertEqual(args[0], "show")
            return source[args[1]]

        with patch("version.product_version", return_value=version), patch.object(preview, "ROOT", self.root), \
                patch.object(preview, "git", side_effect=git), \
                patch("tag_routing.mainline_identity", return_value=facts):
            def check(a, m):
                return preview.tag_inputs(plan, a, m, builder, before_tag=True)

            self.assertEqual(check(approval, manifest), facts)
            with self.assertRaisesRegex(ValueError, "preview has not been admitted"):
                check(dict(approval, sdk_public=True), manifest)
            with self.assertRaisesRegex(ValueError, "preview has not been admitted"):
                check(dict(approval, product_profile=build_flags), dict(manifest, product_profile=build_flags))
            with self.assertRaisesRegex(ValueError, "different build recipe"):
                partial = [arg for arg in recipe["command"] if arg != "--large-archives"]
                check(approval, dict(manifest, build_recipe=dict(recipe, command=partial)))

    def test_beta_toolbox_requires_agreement_in_both_inventories_and_gui(self):
        name = "toolbox-0.3.0-beta.1.zip"
        for include in (True, False):
            files = {name: {}} if include else {}
            explorer = "data-explorer-0.3.0-beta.1.zip"
            files[explorer] = {}
            gui = {"desktop": {}, "starter": {}, "data-explorer": {}}
            if include:
                gui["toolbox"] = {}
            common = dict(release_version="v0.3.0-beta.1", include_toolbox=include)
            manifest = dict(common, attachments=files)
            approval = dict(common, publication_inputs=files, external_windows_gui=gui)
            self.assertEqual(preview.desktop_inventory(manifest, approval), set(files))
            for bad in (None, 0, 1, not include, "true"):
                with self.subTest(include=include, flag=bad), self.assertRaises(ValueError):
                    preview.desktop_inventory(dict(manifest, include_toolbox=bad), approval)
                with self.assertRaises(ValueError):
                    preview.desktop_inventory(manifest, dict(approval, include_toolbox=bad))
            for missing in (dict(manifest, attachments={name: {}} if include else {}),
                            dict(manifest, attachments={**files, "Data-Explorer-old.zip": {}})):
                with self.assertRaisesRegex(ValueError, "Data Explorer"):
                    preview.desktop_inventory(missing, approval)
            wrong = {explorer: {}} if include else {name: {}, explorer: {}}
            with self.assertRaises(ValueError):
                preview.desktop_inventory(dict(manifest, attachments=wrong), approval)
            with self.assertRaises(ValueError):
                preview.desktop_inventory(manifest, dict(approval, publication_inputs=wrong))
            with self.assertRaises(ValueError):
                preview.desktop_inventory(manifest, dict(approval, external_windows_gui={"starter": {}}))
            with self.assertRaises(ValueError):
                preview.desktop_inventory(manifest, dict(approval, publication_inputs={**files, "Toolbox-old.zip": {}}))

    def test_alpha_toolbox_cannot_be_dropped_by_beta_opt_out(self):
        common = dict(release_version="v0.3.0-alpha.3", include_toolbox=False)
        with self.assertRaises(ValueError):
            preview.desktop_inventory(dict(common, attachments={}),
                                      dict(common, external_windows_gui=dict(desktop={}, starter={}), publication_inputs={}))

    def test_three_sdk_archives_are_bound_to_their_own_sources(self):
        import io
        import zipfile

        def archive(commit, data=b"same", abi=1, clean=True):
            result = io.BytesIO()
            with zipfile.ZipFile(result, "w") as sdk:
                info = dict(source_commit=commit, abi_version=abi, engine={"clean": clean})
                sdk.writestr("sdk/manifest.json", json.dumps(info))
                sdk.writestr("sdk/include/example.h", data)
            return result.getvalue()

        head, merge, main = ("a"*40, "b"*40, "c"*40)
        product, qualified, pushed = map(archive, (head, merge, main))
        delta = "sdk/manifest.json#source_commit"
        comparison = dict(product=head, product_zip=preview.sha(product), qualified=merge,
                          qualified_zip=preview.sha(qualified), changed=delta, files=2, equal=1)
        manifest = dict(product_source_commit=head, sdk_sha256=preview.sha(product), sdk_comparison=comparison)

        def check(payload, commit, expected, qualification):
            replay = dict(sdk=preview.sha(expected), sdk_equal=1, only_delta=delta)
            preview.compare_product_sdk(product, payload, {"commit": commit}, manifest, replay, qualification)

        check(qualified, merge, qualified, True)
        check(pushed, main, pushed, False)
        with self.assertRaisesRegex(ValueError, "own source"):
            check(pushed, main, qualified, False)
        with self.assertRaisesRegex(ValueError, "manifest mismatch"):
            check(qualified, main, qualified, False)
        with self.assertRaisesRegex(ValueError, "qualification SDK comparison"):
            check(pushed, main, pushed, True)
        changed = archive(main, b"different")
        with self.assertRaisesRegex(ValueError, "different product SDK member"):
            check(changed, main, changed, False)

        # Recompute the product digest to exercise the comparison after ZIP identity has passed.
        replay = dict(sdk=preview.sha(qualified), sdk_equal=1, only_delta=delta)
        for field in (dict(abi=True), dict(abi=1.0), dict(clean=1)):
            malformed = archive(head, **field)
            digest = preview.sha(malformed)
            altered = dict(manifest, sdk_sha256=digest, sdk_comparison=dict(comparison, product_zip=digest))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "manifest mismatch"):
                preview.compare_product_sdk(malformed, qualified, {"commit": merge}, altered, replay, True)
        for value in (True, 1.0):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "wrong SDK delta"):
                preview.compare_product_sdk(product, qualified, {"commit": merge}, manifest,
                                            dict(replay, sdk_equal=value), True)
            altered = dict(manifest, sdk_comparison=dict(comparison, equal=value))
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "qualification SDK comparison"):
                preview.compare_product_sdk(product, qualified, {"commit": merge}, altered, replay, True)

    def test_supplier_and_public_inventory_are_reopened(self):
        approval = dict(original_release_manifest_sha256="1"*64, public_checksum_sha256="2"*64,
                        publication_inputs={"SBOM.json": {"sha256": "3"*64}}, artifact_sha256="4"*64,
                        sdk_sha256="5"*64)
        supplier = dict(run_id="10", artifact_id="20")
        report = dict(status="pass", cases=dict.fromkeys(preview.CASES, "pass"), tag_source=self.plan["source"],
                      target="linux-x64", plan_id="x", route="verify_release_only", admission_sha256="a"*64,
                      publish=False, release_ready=False, runs=[1, 2], cli=preview.sha(b"cli"),
                      cli_smoke=preview.cli_smoke(), version_stdout_sha256=preview.sha(b"qaplet 0.3.0-alpha.3 (Embed SDK ABI 1)\n"),
                      supplier=supplier, evidence=preview.release_evidence(approval))
        with patch.dict(os.environ, QAPLET_PREVIEW_ROOT=str(self.root)), \
                patch.object(preview, "live_context", return_value=supplier), \
                patch.object(preview, "read_originals", return_value=(approval, [1, 2], b"cli")):
            preview.validate_receipt(report, self.plan, "linux-x64")
            for key in ("evidence", "supplier"):
                for field in report[key]:
                    wrong = dict(report[key], **{field: "6"*64})
                    with self.subTest(field=field), self.assertRaisesRegex(ValueError, "inventory differs"):
                        preview.validate_receipt(dict(report, **{key: wrong}), self.plan, "linux-x64")

    def test_target_contract_runs_and_blocks_without_independent_inputs(self):
        contracts = json.loads((ROOT / "scripts/catalog/contracts.json").read_text(encoding="utf-8"))
        cid = "packaging.release_manifest"
        row, = [i for i in contracts["contracts"] if i["id"] == cid]
        self.assertEqual(row["executor"], "scripts/preview_tag.py:verify")
        for target in ("linux-x64", "win-x64"):
            cmd, report, _, _ = _compat_context(
                cid, row["compatibility"], target, "", self.root / target, {"plan_path": "plan.json"})
            self.assertEqual(cmd[2:7], ["verify", "--plan", "plan.json", "--target", target])
            report.parent.mkdir(parents=True)
            env = dict(os.environ, QAPLET_PREVIEW_ROOT="")
            self.assertEqual(cmd[:2], ["python", "scripts/preview_tag.py"])
            task = subprocess.run(cmd, env=env, executable=sys.executable, cwd=ROOT, check=False)
            self.assertEqual(task.returncode, 1)
            raw = json.loads(report.read_bytes())
            self.assertEqual(report_status(raw, task.returncode, cid)[0], "blocked")
            self.assertEqual(raw["route"], "full_qualification_required")
            self.assertFalse(raw["publish"] or raw["release_ready"])

    def test_native_replay_rejects_partial_executed_matrix_even_with_matching_digest(self):
        import zipfile
        from unittest.mock import Mock
        from verification_catalog import load_contracts
        from verification_runner import input_digest_for

        target, cid = "linux-x64", "planner.plan_generation"
        catalog = load_contracts()
        origin = dict(commit="a"*40, run_id="2", attempt="1", repository="example/repo")
        plan = dict(plan_id="p", source=origin, execution_mode="native", workloads=["w"],
                    delivery_intent="qualification", artifacts=["evidence_bundle"])
        manifest = Mock(signature="m", file_sha="f")
        complete = {"include": [{"target": target}, {"target": "win-x64"}]}
        for count in (2, 1):
            raw = json.dumps({"include": complete["include"][:count]}).encode()
            archive = self.root / "evidence.zip"
            with zipfile.ZipFile(archive, "w") as supply:
                supply.writestr("results/linux-x64/_executions/planner_plan_generation.json", raw)
            lineage = dict(manifest_sha256="m", manifest_file=dict(sha256="f"), plan_id="p", consumed_inputs=[],
                           origin=origin, execution=origin, raw_report=dict(sha256=preview.sha(raw)))
            receipt = dict(contract_id=cid, source_commit=origin["commit"], status="pass", cases={},
                           producer_manifest="supply", command=["plan"], workload_id="w", execution_mode="native",
                           delivery_intent=plan["delivery_intent"], executor=catalog[cid].executor,
                           artifact_lineage=lineage, host=dict(target=target, arch="x86_64", os="Linux"),
                           input_digest=input_digest_for(cid, target, catalog[cid].compatibility, []))
            dest = self.root / str(count)
            with zipfile.ZipFile(archive) as src, patch("verification_evidence.matrix", return_value=complete):
                args = (src, dest, plan, manifest, [(target, receipt)], catalog)
                if count == 2:
                    preview.replay_native(*args)
                    manifest.verify_plan.assert_called_once_with(plan, sdk_repeat=dest / "sdk-repeat")
                else:
                    with self.assertRaisesRegex(ValueError, "executed matrix"):
                        preview.replay_native(*args)

    def test_plan_binding(self):
        report = dict(status="pass", cases=dict.fromkeys(preview.CASES, "pass"), tag_source=self.plan["source"],
                      target="linux-x64", plan_id="x", route="verify_release_only", admission_sha256="a"*64,
                      publish=False, release_ready=False, runs=[1, 2], cli="d"*64,
                      cli_smoke=preview.cli_smoke(), version_stdout_sha256=preview.sha(b"qaplet 0.3.0-alpha.3 (Embed SDK ABI 1)\n"))
        def check(value):
            preview.compare_receipt(value, self.plan, "linux-x64", "a"*64, [1, 2], "d"*64)

        check(report)
        for field in report["cli_smoke"]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "unbound"):
                check(dict(report, cli_smoke=dict(report["cli_smoke"], **{field: "0"*64})))
        with self.assertRaisesRegex(ValueError, "unbound"):
            check(dict(report, cli_smoke=None))
        for item in (dict(report, runs=[2, 3]), dict(report, cli="e"*64)):
            with self.assertRaises(ValueError):
                check(item)
        for key, bad in dict(status="blocked", admission_sha256="9"*64, cases={}, target="win-x64",
                             publish=True, release_ready=True, runs=[True, 2], cli="", plan_id="y",
                             version_stdout_sha256="7"*64, tag_source={}).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(dict(report, **{key: bad}))

    def test_gate_cannot_trust_well_formed_consumer_claims_without_reopening_approval(self):
        with patch.dict(os.environ, QAPLET_PREVIEW_ROOT=str(self.root)):
            for target in ("linux-x64", "win-x64"):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, "missing evidence"):
                    preview.validate_receipt(dict(admission_sha256="a"*64, runs=[1, 2], cli="d"*64),
                                             self.plan, target)

    def test_preview_ref_and_private_sdk_must_match_current_product(self):
        from version import tag, product_version
        fields = ("release_channel", "product_source_commit", "qualified_merge_commit", "source_tree",
                  "product_profile", "sdk_profile", "sdk_sha256", "artifact_sha256", "qualification_run_id",
                  "qualification_attempt")
        for ref, sdk in ((tag(), "0.2.0-alpha.3"), ("v1.2.3-alpha.1", product_version())):
            request = dict.fromkeys(fields)
            request.update(release_version=ref, release_commit="a"*40, sdk_version=sdk)
            plan = dict(self.plan, source=dict(self.plan["source"], ref="refs/tags/" + ref))
            with self.subTest(ref=ref, sdk=sdk), self.assertRaisesRegex(ValueError, "VERSION"):
                preview.tag_inputs(plan, request, request, None)

    def test_ordinary_and_stable_events_do_not_use_preview_admission(self):
        for version in ("v0.3.0", "v0.3.0-rc.1", "v0.3.0-alpha.4"):
            with self.subTest(version=version), self.assertRaises(ValueError):
                preview.tag_inputs(self.plan, dict(release_version=version), {}, None)

    def test_independent_approval_is_required_before_reading_product(self):
        file = self.root / "PREVIEW-ADMISSION.json"
        file.write_bytes(b"{}")
        for pin in ("", "x"*64, "a"*64):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                preview.evaluate(self.plan, "linux-x64", self.root, pin, datetime.now(timezone.utc))

    def test_before_tag_uses_both_real_consumers_but_never_grants_qualification(self):
        import preview_preflight as before
        cid = "packaging.release_manifest"
        tag = "v0.3.0-beta.1"
        with patch.object(before, "git", side_effect=lambda *args: b"a"*40 if args[0] == "rev-parse" else b""):
            plan = before.release_plan(tag)
            self.assertEqual(plan["gate_scope"], "release")
            with patch.object(before, "matrix", return_value={"include": [{"target": "linux-x64",
                                                                           "contracts": [cid]}]}):
                with self.assertRaisesRegex(ValueError, "missing preview consumer"):
                    before.release_plan(tag)
            with patch.object(before, "_compat_context", return_value=(["python", "missing"], None, [], {})):
                with self.assertRaisesRegex(ValueError, "arguments differ"):
                    before.release_plan(tag)
            for value in ("v1.0.0", "v1.0.0-rc.1"):
                with self.assertRaisesRegex(ValueError, "alpha or beta"):
                    before.release_plan(value)
            env = dict(QAPLET_PREVIEW_ROOT=str(self.root), QAPLET_PREVIEW_RUN_ID="2", QAPLET_PREVIEW_ARTIFACT_ID="3")
            with patch.dict(os.environ, env), self.assertRaisesRegex(ValueError, "missing evidence"):
                before.inspect(tag, "linux-x64")
            with patch.dict(os.environ, GITHUB_ACTIONS="true"), self.assertRaisesRegex(ValueError, "local"):
                before.inspect(tag, "linux-x64")
        self.assertNotEqual(report_status(dict(status="observed", route="preview_preflight"), 0, cid)[0], "pass")

    def test_preview_cli_requires_pack_verify_and_run(self):
        from types import SimpleNamespace
        import qjb

        def invoke(command, cwd, **kwargs):
            args = command[command.index(str(Path(cwd, "qaplet.com"))) + 1:]
            if args[0] == "pack":
                qjb.pack(Path(cwd, "example"), Path(cwd, "preview.qjb"))
            output = {"pack": b"", "run": b"qaplet-preview-ok\n",
                      "verify": b"verified 'app/main.mjs' (4 members, unsigned); static checks only, application not executed\n"}
            return SimpleNamespace(returncode=0, stderr=b"", stdout=b"wrong" if args[0] == bad else output[args[0]])

        with patch.object(preview.subprocess, "run", side_effect=invoke):
            for bad in ("pack", "verify", "run"):
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "failed " + bad):
                    preview.cli_smoke(b"fixture")
            bad = ""
            self.assertEqual(preview.cli_smoke(b"fixture"), preview.cli_smoke())

    def test_only_release_consumers_stage_explicit_artifact(self):
        ci = json.loads((ROOT / ".github/workflows/ci.yml").read_bytes())
        steps = ci["jobs"]["consumers"]["steps"]
        stage, = [s for s in steps if s.get("name") == "Stage approved preview evidence"]
        self.assertIn("github.ref_type == 'tag'", stage["if"])
        self.assertIn("packaging.release_manifest", stage["if"])
        self.assertEqual(stage["with"]["artifact-ids"], "${{ vars.QAPLET_PREVIEW_ARTIFACT_ID }}")
        self.assertEqual(stage["with"]["run-id"], "${{ vars.QAPLET_PREVIEW_RUN_ID }}")
        for kind, name in (("consumers", "Run selected contract matrix"), ("build", "Evaluate semantic evidence gate")):
            step, = [s for s in ci["jobs"][kind]["steps"] if s.get("name") == name]
            for key in ("PIN", "RUN_ID", "ARTIFACT_ID"):
                self.assertIn("vars.QAPLET_PREVIEW_" + key, step["env"]["QAPLET_PREVIEW_" + key])
            self.assertIn("approved-preview", step["env"]["QAPLET_PREVIEW_ROOT"])
            stages = [s for s in ci["jobs"][kind]["steps"] if s.get("with", {}).get("artifact-ids")
                      == stage["with"]["artifact-ids"]]
            self.assertEqual(len(stages), 1)


if __name__ == "__main__":
    unittest.main()
