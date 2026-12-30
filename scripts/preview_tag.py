#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read-only preview manifest contract. A pass cannot authorize publishing."""
import argparse
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import zipfile

import ci_network
from version import check_tag, check_version, parse_version, ROOT
from tag_routing import file_digest, git, identity, require, sha
from verification_release import check_qualification
from workflow_support import parse_evidence_json

CASES = ("tag", "inputs", "qualification", "main", "inventory", "cli_version", "cli_pack", "cli_verify", "cli_run")
PROFILE = "Network + Installer"
REPOSITORY = "moorefu/qaplet"
ALPHA3_COMMIT = "1a2dded2e07cc84502cd9ed6aa8c10b1025e2584"


def route(ref):
    if not ref.startswith("refs/tags/v"):
        return "unsupported"
    try:
        parse_version(ref.removeprefix("refs/tags/v"))
    except ValueError:
        return "unsupported"
    if re.fullmatch(r"refs/tags/v[0-9]+\.[0-9]+\.[0-9]+-(alpha|beta)\.[1-9][0-9]*", ref):
        return "preview"
    if re.fullmatch(r"refs/tags/v[0-9]+\.[0-9]+\.[0-9]+-rc\.[1-9][0-9]*", ref):
        return "rc_rehearsal"
    if re.fullmatch(r"refs/tags/v[0-9]+\.[0-9]+\.[0-9]+", ref):
        return "stable"
    return "unsupported"


def selection(plan, target):
    from verification_lineage import _digest
    from verification_plan import matrix

    body = {key: value for key, value in plan.items() if key not in ("plan_id", "compatibility")}
    require(target in {"linux-x64", "win-x64"} and plan["plan_id"] == _digest(body)
            and plan["gate_scope"] == plan["verification_level"] == "release"
            and plan["delivery_intent"] == "release_candidate" and plan["release_ready"] is False
            and any(c["id"] == "packaging.release_manifest" and c["required"] is True for c in plan["contracts"])
            and any(row["target"] == target and "packaging.release_manifest" in row["contracts"]
                    for row in matrix(plan)["include"]), "not a required release selection")


def live_context(plan, target):
    source = plan["source"]
    channel = route(source["ref"])
    require(channel == "preview", channel + " requires separate admission")
    require(os.environ.get("GITHUB_ACTIONS") == "true", "use preview_history.py for local replay")
    for key, env in (("commit", "SHA"), ("ref", "REF"), ("run_id", "RUN_ID"),
                     ("attempt", "RUN_ATTEMPT"), ("repository", "REPOSITORY"), ("event", "EVENT_NAME")):
        require(source[key] == os.environ["GITHUB_" + env], "wrong execution context")
    check_tag(source["ref"].removeprefix("refs/tags/"))
    selection(plan, target)
    require(source["commit"] == git("rev-parse", "HEAD").decode().strip()
            and source["workflow"] == file_digest(Path(".github/workflows/ci.yml")), "wrong active workflow")
    supplier = {key: os.environ["QAPLET_PREVIEW_" + key.upper()] for key in ("run_id", "artifact_id")}
    require(all(re.fullmatch("[1-9][0-9]*", v) for v in supplier.values())
            and supplier["run_id"] != source["run_id"], "independent preview artifact required")
    return supplier


def checked(path, digest):
    require(path.is_file() and not path.is_symlink(), "missing evidence file")
    raw = path.read_bytes()
    require(sha(raw) == digest, "changed " + path.name)
    return parse_evidence_json(raw)


def desktop_inventory(manifest, admission):
    """Freeze optional Beta Toolbox participation in both independent inputs."""
    version = manifest["release_version"]
    require(version == admission["release_version"] and route("refs/tags/" + version) == "preview",
            "wrong preview version")
    toolbox = True
    if "-beta." in version:
        toolbox = manifest.get("include_toolbox")
        require(type(toolbox) is bool and admission.get("include_toolbox") is toolbox,
                "explicit matching Beta Toolbox decision required")
    applications = {"desktop", "starter"}
    if "-beta." in version:
        applications.add("data-explorer")
    filename = "toolbox-" + version[1:] + ".zip"
    if toolbox:
        applications.add("toolbox")
    require(set(admission["external_windows_gui"]) == applications,
            "wrong preview GUI evidence set")
    for names in (manifest["attachments"], admission["publication_inputs"]):
        require({name for name in names if name.lower().startswith("toolbox-")}
                == ({filename} if toolbox else set()), "wrong Toolbox attachment")
    attachments = {filename} if toolbox else set()
    if "data-explorer" in applications:
        explorer = "data-explorer-" + version[1:] + ".zip"
        for names in (manifest["attachments"], admission["publication_inputs"]):
            require({name for name in names if name.lower().startswith("data-explorer-")}
                    == {explorer}, "wrong Data Explorer attachment")
        attachments.add(explorer)
    return attachments


def packaging_policy(manifest, admission):
    """Read the attachment decision from the qualified source, before any artifact exists."""
    version = manifest["release_version"]
    if manifest["release_commit"] == ALPHA3_COMMIT:
        return
    source = git("show", manifest["release_commit"] + ":VERSION")
    declared = parse_version(source.decode("ascii").removesuffix("\n"))
    require(source == (ROOT / "VERSION").read_bytes()
            and version == admission["release_version"] == "v" + declared,
            "release VERSION differs from checkout or preview inputs")
    if "-beta." not in version:
        return
    path = "scripts/catalog/preview-packaging.json"
    raw = git("show", manifest["release_commit"] + ":" + path)
    policy = parse_evidence_json(raw)
    require(set(policy) == {"include_toolbox"}
            and type(policy["include_toolbox"]) is bool
            and policy["include_toolbox"] is manifest["include_toolbox"] is admission["include_toolbox"]
            and sha(raw) == manifest["build_recipe"]["packaging_sha256"] == admission["packaging_sha256"],
            "different pre-build packaging policy")


def gui_inputs(manifest, admission):
    version = manifest["release_version"][1:]
    gui = admission["external_windows_gui"]
    # Only the immutable Alpha.3 observation predates per-window artifact bindings.
    if manifest["release_commit"] == ALPHA3_COMMIT and version == "0.3.0-alpha.3":
        require(sha(json.dumps(gui, sort_keys=True, separators=(",", ":")).encode()) ==
                "4cc8c55df4d408fb1930a3bcd6470abc4f8192838471a7db79d5308221279c7e", "changed historical GUI")
        return
    names = {"desktop": "qaplet", "starter": "desktop-starter", "toolbox": "toolbox",
             "data-explorer": "data-explorer"}
    for app, observation in gui.items():
        name = f"{names[app]}-{version}.zip"
        require(observation.get("application") == app and observation.get("attachment") == name
                and observation.get("sha256") == manifest["attachments"][name]
                == admission["publication_inputs"][name]["sha256"], "unbound GUI input")


def tag_inputs(plan, admission, manifest, builder, *, before_tag=False):
    source = plan["source"]
    version = admission["release_version"]
    require(route("refs/tags/" + version) == "preview", "not a preview tag")
    require(plan["gate_scope"] == plan["verification_level"] == "release"
            and source["event"] == "push" and source["repository"] == REPOSITORY
            and source["ref"] == "refs/tags/" + version, "not a release tag push")
    for key in ("release_version", "release_channel", "release_commit", "product_source_commit",
                "qualified_merge_commit", "source_tree", "product_profile", "sdk_profile", "sdk_version",
                "sdk_sha256", "artifact_sha256", "qualification_run_id", "qualification_attempt"):
        require(manifest[key] == admission[key], "different " + key)
    historical = manifest["release_commit"] == ALPHA3_COMMIT
    if historical:
        require(not before_tag and os.environ.get("GITHUB_ACTIONS") != "true"
                and version == "v0.3.0-alpha.3" and manifest["sdk_version"] == "0.2.0-alpha.3"
                and source["run_id"] == "52107140061" and source["attempt"] == "1",
                "historical Alpha.3 observation only")
    else:
        check_tag(version)
        check_version(manifest["sdk_version"])
    desktop_inventory(manifest, admission)
    require(admission["kind"] == "independent-preview-admission"
            and admission["status"] == "PREVIEW_ADMISSION_PASSED" and admission["preview_ready"] is True
            and admission["release_channel"] == "preview" and admission["product_profile"] == PROFILE
            and admission["windows_gui_status"] == "pass"
            and all(isinstance(record["frames"], list) and len(record["frames"]) >= 2
                    and all(re.fullmatch("[a-f0-9]{64}", digest) for digest in record["frames"])
                    for record in admission["external_windows_gui"].values())
            and admission["sdk_profile"] == "default" and admission["sdk_public"] is False,
            "preview has not been admitted")
    for obj in (admission, manifest):
        require(obj["release_ready"] is False and type(obj["sdk_abi"]) is int and obj["sdk_abi"] == 1,
                "wrong ABI or stable release")
    commits = [manifest[k] for k in ("release_commit", "product_source_commit", "qualified_merge_commit")]
    require(all(re.fullmatch("[a-f0-9]{40}", c) for c in commits), "invalid commit")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # PR test merges can become unreachable after merging. Only fetch the approved object.
        if subprocess.run(["git", "cat-file", "-e", commits[2] + "^{commit}"], check=False).returncode:
            subprocess.run(["git", "fetch", "--no-tags", "--no-write-fetch-head",
                            "https://github.com/" + REPOSITORY + ".git", commits[2]], check=True, timeout=120)
    if before_tag:
        from tag_routing import mainline_identity

        require(os.environ.get("GITHUB_ACTIONS") != "true"
                and not git("tag", "--list", version).strip()
                and git("rev-parse", "HEAD").decode().strip() == commits[0], "expected an untagged local candidate")
        facts = mainline_identity(*commits)
    else:
        facts = identity(version, *commits)
    require(commits[0] == source["commit"] == source["head"] and facts["tree"] == manifest["source_tree"]
            and admission["ordered_parents"] == manifest["parents"] == [facts["base"], commits[1]]
            and all(source[k] == facts[k] for k in ("tree", "inputs", "workflow")), "tag source changed")
    locks = manifest["dependency_locks"]
    require(locks["toolchains/qaplet.lock.json"] == facts["inputs"] and "toolchains/cosmocc.lock.json" in locks
            and "third_party/quickjs/source.lock.json" in locks, "incomplete lock set")
    for path, digest in locks.items():
        require(sha(git("show", commits[0] + ":" + path)) == digest, "lock mismatch")
    packaging_policy(manifest, admission)
    gui_inputs(manifest, admission)
    recipe = manifest["build_recipe"]
    if historical:
        flags = ("--m4-provider", "--installer", "--check-builtins")
    else:
        from verification_product import PROFILE as flags
    require(recipe["builder"] == file_digest(builder)
            and recipe["command"] == ["python3", "-B", "scripts/qjb_preview.py", "build",
                                      *flags, "-o", "OUT"]
            and recipe["input_summary"]["toolchain_lock_digest"] == facts["inputs"]
            and recipe["input_summary"]["toolchain_archive_digest"] ==
            manifest["toolchain_identity"]["cosmocc"]["archive"]["sha256"], "different build recipe")
    return facts


def replay_native(archive, directory, plan, sealed, rows, catalog):
    """Replay the ordinary SDK, worker and native gates against the transported originals."""
    from ci_evidence import members
    from verification_evidence import _problem

    for item in members(archive, 4 * 1024**3, portable_names=True):
        name = item.filename
        if item.is_dir() or not (name.startswith(("sdk-repeat/", "hosted/", "pages/", "isolated/", "windows/"))
                or name in {"core.json", "provider-catalog.json", "failure-inventory.json"}
                or (name.startswith("results/") and name.endswith((".json", ".strace.log")))):
            continue
        path = directory / name
        reserved = os.path.isreserved(path) if hasattr(os.path, "isreserved") else path.is_reserved()
        require(not reserved and path.resolve().is_relative_to(directory.resolve()),
                "invalid preview evidence path")
        path.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(item) as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst)
    sealed.verify_plan(plan, sdk_repeat=directory / "sdk-repeat")
    for target, receipt in rows:
        cid = receipt["contract_id"]
        require(cid != "packaging.release_manifest", "a tag cannot qualify its own preview")
        error = _problem(plan, catalog[cid], target, receipt, sealed, directory / "results" / target)
        require(not error, target + "/" + cid + ": " + error)


def sdk_json(value):
    """Preserve scalar types when comparing SDK records, including nested flags and counters."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def compare_product_sdk(product, qualified, source, manifest, replay, qualification):
    """Compare the two real archives, allowing only the recorded source commit to differ."""
    from ci_evidence import members

    require(sha(product) == manifest["sdk_sha256"] and sha(qualified) == replay["sdk"],
            "SDK ZIP does not match its own source")
    with zipfile.ZipFile(io.BytesIO(product)) as candidate, zipfile.ZipFile(io.BytesIO(qualified)) as original:
        names = {item.filename for item in members(original, 512 * 1024**2, portable_names=True)}
        require(names == {item.filename for item in members(candidate, 512 * 1024**2, portable_names=True)},
                "different SDK member inventory")
        key = "sdk/manifest.json"
        info = parse_evidence_json(original.read(key))
        actual = parse_evidence_json(candidate.read(key))
        require(info["source_commit"] == source["commit"]
                and type(info["abi_version"]) is int and info["abi_version"] == 1
                and sdk_json(actual) == sdk_json(dict(info, source_commit=manifest["product_source_commit"])),
                "SDK source or manifest mismatch")
        for name in names - {key}:
            require(original.read(name) == candidate.read(name), "different product SDK member " + name)
        delta = key + "#source_commit"
        require(replay["only_delta"] == delta and type(replay["sdk_equal"]) is int
                and replay["sdk_equal"] == len(names) - 1, "wrong SDK delta")
        if qualification:
            comparison = dict(product=manifest["product_source_commit"], product_zip=sha(product),
                              qualified=source["commit"], qualified_zip=sha(qualified), changed=delta,
                              files=len(names), equal=len(names)-1)
            require(sdk_json(manifest["sdk_comparison"]) == sdk_json(comparison),
                    "wrong qualification SDK comparison")


def check_combined_cli(files, programs):
    require(files["combined/qaplet-one.com"] == programs["qaplet.com"]
            and files["combined/qaplet-one.com"] != files["network/qaplet-one.com"],
            "public CLI differs from the qualified Network + Installer image")


def check_offline_programs(files, offline):
    from ci_network import APPS

    names = ["qaplet-one.com", *(app + ext for app in APPS for ext in (".com", ".qjb"))]
    require(all(files["combined/" + name] == offline.get(name) for name in names),
            "Windows offline applications differ from network kit")


def replay_network(archive, root, source, sealed, version, programs):
    """The network kit is an independent upload, not the SDK supplier."""
    import sdk
    from ci_evidence import unpack

    kit = root / "network-kit"
    unpack(archive, kit, 512 * 1024**2, portable_names=True)
    raw = (kit / "manifest.json").read_bytes()
    files = {p.relative_to(kit).as_posix(): file_digest(p) for p in kit.rglob("*")
             if p.is_file() and p != kit / "manifest.json"}
    origin = dict(commit=source["commit"], run=source["run_id"], attempt=source["attempt"],
                  locks={name: sha(git("show", source["commit"] + ":toolchains/" + name))
                         for name in ci_network.PROFILE_LOCKS})
    require(parse_evidence_json(raw) == dict(origin, files=files), "wrong network supplier or inventory")
    ci_network.validate_files(files, kit=kit, root=sdk.ROOT)
    check_combined_cli(files, programs)
    trial = parse_evidence_json((root / "isolated/offline.json").read_bytes())
    check_offline_programs(files, trial["program_identity"])
    for profile in ci_network.PROFILES:
        matrix = parse_evidence_json((kit / profile / "matrix.json").read_bytes())
        require(version == "qaplet " + matrix["identity"]["version"] + " (Embed SDK ABI 1)",
                "different network profile version")
    for name, row in sealed.files.items():
        if name.startswith("network/"):
            require(files[name] == row["sha256"], "different network producer")
    for host, directory in (("linux-x64", "hosted"), ("win-x64", "windows")):
        receipt = parse_evidence_json((root / directory / "receipt.json").read_bytes())
        differential = root / "results" / host / "_executions/network_loopback.json"
        ci_network.replay_receipt(host, sha(raw), receipt, origin, kit,
                                  differential=parse_evidence_json(differential.read_bytes()), version=version)


def supplements(root, plan, gate, sealed, paths, expected, replay, version, programs, release_commit):
    from verification_evidence import check_negatives, check_variants, replay_pages
    from verification_release import check_originals

    if "evidence_bundle" in plan["artifacts"]:
        name = "m3-ubuntu-sdk"
        sdk = paths[name]
        selected = dict(id=replay["originals"][name]["artifact_id"], name=sdk.stem,
                        archive=dict(sha256=file_digest(sdk), size_bytes=sdk.stat().st_size))
        check_originals(plan, gate, root, sealed, [selected], set(expected))
        replay_network(paths["offline-trial"], root, plan["source"], sealed, version, programs)
        if release_commit != ALPHA3_COMMIT:
            from verification_product import readback
            readback(sealed, plan["targets"], root / "results", root / "network-kit/combined")
        return
    check_negatives(root, plan, sealed)
    check_variants(plan, root, sealed.file_sha)
    if "page_variant" in plan["artifacts"]:
        pages = parse_evidence_json((root / "pages/variant.json").read_bytes())
        replay_pages(plan, root, sealed, pages["report_sha256"] if plan["page_size"] == 65536 else "")
    if "windows_trial" in plan["artifacts"]:
        offline = root / "isolated"
        receipt = parse_evidence_json((offline / "variant.json").read_bytes())
        trial = ci_network.replay_offline(offline, plan["source"], plan["plan_id"], sealed.file_sha,
                                          receipt["input_digest"], version=version)
        require(trial == parse_evidence_json((offline / "offline.json").read_bytes())
                and trial["candidate_identity"]["profile"] == "network", "wrong main offline trial")


def original_payload(paths, plan, gate, replay, recipe, supply, expected, product_sdk, manifest):
    """Re-read the actual producer, plan, decisions and SDK from pinned archives."""
    from verification_catalog import load_contracts
    from verification_lineage import ProducerManifest
    from verification_model import receipt_from_dict
    from verification_plan import matrix
    from verification_runner import input_digest_for, report_status

    catalog = load_contracts()

    def doc(archive, name):
        require(archive.namelist().count(name) == 1, "missing or duplicate " + name)
        return parse_evidence_json(archive.read(name))

    with zipfile.ZipFile(paths["verification-plan"]) as origin, zipfile.ZipFile(paths["evidence-bundle"]) as proof:
        require(doc(origin, "plan.json") == plan == doc(proof, "plan.json")
                and doc(proof, "gate.json") == gate and doc(origin, "matrix.json") == doc(proof, "matrix.json") == matrix(plan),
                "archived plan or gate differs")
        producer = doc(proof, "hosted/manifest.json")
        source = plan["source"]
        require(producer["origin"] == source and producer["plan_id"] == plan["plan_id"]
                and producer["source_tree"] == source["tree"] and producer["source_commit"] == source["commit"],
                "producer identity differs")
        for key in ("toolchain_lock_digest", "toolchain_archive_digest", "quickjs_tree_digest",
                    "patchset_digest", "recipe_digest", "build_script_digest", "source_tree_digest"):
            require(producer["input_summary"][key] == recipe["input_summary"][key], "supply changed " + key)
        signature = sha(proof.read("hosted/manifest.json"))
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "manifest.json"
            path.write_bytes(proof.read("hosted/manifest.json"))
            sealed = ProducerManifest(path, source["commit"], plan["plan_id"])
            sealed.verify_selection(plan)
        rows = []
        seen = set()
        names = set(proof.namelist())
        require(len(names) == len(proof.namelist()), "duplicate evidence")
        for row in doc(origin, "matrix.json")["include"]:
            target = row["target"]
            root = "results/" + target + "/"
            summary = doc(proof, root + "matrix-summary.json")
            require(summary["plan_id"] == plan["plan_id"] and summary["target"] == target
                    and [r["contract_id"] for r in summary["receipts"]] == row["contracts"], "missing receipt")
            for receipt in summary["receipts"]:
                cid = receipt["contract_id"]
                key = (target, cid)
                lineage = receipt["artifact_lineage"]
                report = lineage["raw_report"]
                body = proof.read(root + report["path"])
                receipt_from_dict(receipt)
                inputs = lineage["consumed_inputs"]
                sealed.verify_inputs(inputs)
                status, _, cases = report_status(parse_evidence_json(body), 0, cid,
                                                 full_native="evidence_bundle" in plan["artifacts"])
                if (cid == "runtime.startup" and "evidence_bundle" in plan["artifacts"]
                        and manifest["release_commit"] != ALPHA3_COMMIT):
                    from verification_product import startup_cases
                    cases.update(startup_cases())
                require(status == "pass" and receipt["cases"] == cases
                        and receipt["input_digest"] == input_digest_for(cid, target, catalog[cid].compatibility, inputs)
                        and receipt["executor"] == catalog[cid].executor
                        and lineage["manifest_sha256"] == sealed.signature and lineage["plan_id"] == plan["plan_id"],
                        "raw executor results differ")
                require(key not in seen and receipt["schema_version"] == 2 and receipt["status"] == "pass"
                        and receipt["target"] == target and receipt["source_commit"] == source["commit"]
                        and lineage["origin"] == source and lineage["manifest_file"]["sha256"] == signature
                        and lineage["execution"] == {k: source[k] for k in ("commit", "repository", "attempt", "run_id")}
                        and receipt == doc(proof, root + target + "-" + cid.replace(".", "_") + ".json")
                        and len(body) == report["size_bytes"] and sha(body) == report["sha256"], "wrong receipt")
                rows.append((target, receipt))
                seen.add(key)
        with tempfile.TemporaryDirectory() as scratch:
            replay_native(proof, Path(scratch), plan, sealed, rows, catalog)
            supplements(Path(scratch), plan, gate, sealed, paths, expected, replay,
                        "qaplet " + manifest["release_version"][1:] + " (Embed SDK ABI 1)",
                        manifest["programs"], manifest["release_commit"])
        require(seen == expected and len(seen) == replay["receipt_count"], "original receipt count differs")
    with zipfile.ZipFile(paths[supply]) as sdk:
        prefix = "sdk/" if supply == "portable-supply" else ""
        if prefix:
            require(doc(sdk, "manifest.json") == producer, "different main supplier")
        name = prefix + "artifacts/qaplet-sdk.zip"
        require(sdk.namelist().count(name) == 1, "missing or duplicate SDK")
        payload = sdk.read(name)
        compare_product_sdk(product_sdk, payload, source, manifest, replay, not prefix)
        build = doc(sdk, prefix + "build.json")
        def match_file(key, body):
            sealed.verify_inputs([dict(path=key, sha256=sha(body), size_bytes=len(body))])

        match_file("sdk/build.json", sdk.read(prefix + "build.json"))
        match_file("sdk/artifacts/qaplet-sdk.zip", payload)
        require(all(build["ci"][key] == source[field] for key, field in
                    (("run_id", "run_id"), ("run_attempt", "attempt"), ("commit", "commit"))), "wrong build attempt")
        require(sha(payload) == replay["sdk"] and build["status"] == "pass"
                and build["input_lock"]["sha256"] == source["inputs"]
                and build["sdk_recipe"]["git_commit"] == source["commit"], "different SDK build")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            members = {item["file"]: item for item in build["package"]["members"]}
            require(len(archive.namelist()) == len(members) == len(build["package"]["members"])
                    and set(archive.namelist()) == set(members), "SDK member set differs")
            for member, row in members.items():
                body = archive.read(member)
                require(len(body) == row["size_bytes"] and sha(body) == row["sha256"], "SDK member differs")
                match_file("sdk/artifacts/" + member, body)
            info = doc(archive, "sdk/manifest.json")
            require(info["source_commit"] == source["commit"] and info["version"] == recipe["sdk_version"],
                    "wrong SDK identity")


def run_origin(manifest, qualifier, facts, source, plan, gate, replay, record, jobs):
    """Bind qualification and push independently, including their different artifact heads."""
    run, attempt = source["run_id"], source["attempt"]
    event, expected_job = "push", "push evidence"
    head = commit = manifest["release_commit"]
    base = facts["base"]
    if qualifier:
        if "platform_scope" in plan:
            from verification_catalog import validate_platforms

            require(validate_platforms(plan) == "all", "five native platforms required")
            event, expected_job = "workflow_dispatch", "workflow_dispatch evidence"
            base = ""
            require(manifest["qualified_merge_commit"] == commit, "dispatch must qualify the release commit")
        else:
            # Before platform selection, a five-host PR tested a separate merge commit.
            event, expected_job = "pull_request", "build"
            head = manifest["product_source_commit"]
            commit = manifest["qualified_merge_commit"]
            require(re.fullmatch(r"refs/pull/[1-9][0-9]*/merge", source["ref"])
                    and commit != manifest["release_commit"], "invalid historical merge origin")
    if event != "pull_request":
        require(record["head_branch"] == "main" and source["ref"] == "refs/heads/main", "not main")
    require(plan["source"] == gate["source"] == source == replay["source"]
            and plan["plan_id"] == gate["plan_id"] == replay["plan_id"]
            and source["commit"] == commit == replay["commit"] and record["head_sha"] == source["head"] == head
            and source["base"] == base and all(source[k] == facts[k] for k in ("tree", "inputs", "workflow")), "source mismatch")
    require(record["repository"]["full_name"] == source["repository"] == REPOSITORY
            and record["path"] == ".github/workflows/ci.yml"
            and record["event"] == source["event"] == event and record["status"] == "completed"
            and record["conclusion"] == "success", "invalid original run")
    for value, expected in ((record["id"], int(run)), (record["run_attempt"], int(attempt)),
                            (record["repository"]["id"], 1440808250), (record["workflow_id"], 463757936)):
        require(type(value) is int and value == expected, "wrong numeric origin")
    selected = [j for j in jobs["jobs"] if j["name"] == expected_job]
    require(len(jobs["jobs"]) == jobs["total_count"] and len(selected) == 1 and selected[0]["conclusion"] == "success"
            and selected[0]["head_sha"] == head
            and str(selected[0]["run_id"]) == run and str(selected[0]["run_attempt"]) == attempt,
            "missing required job")
    return head


def main_receipts(plan, gate):
    """Reconcile every main gate row, including the separately delivered environment checks."""
    from verification_catalog import load_contracts, load_policies, load_targets
    from verification_evidence import _scope
    from verification_lineage import _digest
    from verification_plan import matrix

    body = {k: v for k, v in plan.items() if k not in ("compatibility", "plan_id")}
    require(_digest(body) == plan["plan_id"] == gate["plan_id"]
            and plan["schema_version"] == gate["schema_version"]
            and plan["gate_scope"] == gate["gate_scope"] == "core"
            and plan["verification_level"] == gate["verification_level"]
            and gate["conclusion"] == "verification_gate" and gate["release_ready"] is False
            and "portable_supply" in plan["artifacts"] and "evidence_bundle" not in plan["artifacts"],
            "wrong main plan or gate")
    contracts, policies, targets = load_contracts(), load_policies(), load_targets()
    native = {(row["target"], cid) for row in matrix(plan)["include"] for cid in row["contracts"]}
    require(plan["delivery_intent"] == "integration" and plan["targets"] == list(policies["integration_targets"]),
            "expected a main integration push")
    scopes = {}
    for target, cid in native:
        scope = _scope(contracts[cid], target, policies, targets, "core")
        # Every integration target is mandatory, including normally optional platforms.
        scopes[target, cid] = "core" if scope == "platform_optional" else scope
    if "page_variant" in plan["artifacts"]:
        scopes["linux-arm64", "pagesize.compatibility"] = "core"
    if "windows_trial" in plan["artifacts"]:
        scopes["win-x64", "qualification.windows_trial"] = "core"
    rows = gate["decisions"]
    require(native and len(rows) == len(scopes) and {(r["target"], r["contract_id"]) for r in rows} == scopes.keys()
            and all(r["gate_scope"] == scopes[r["target"], r["contract_id"]]
                    and r["required"] is (r["gate_scope"] == "core")
                    and r["status"] == r["scope_status"] == "pass" for r in rows)
            and gate["required"] == [r for r in rows if r["required"]]
            and gate["required_pass"] == len(gate["required"])
            and not gate["classification_counts"]
            and not any(gate[k] for k in ("required_failures", "optional_failures", "qualification_failures",
                                          "release_failures", "not_implemented")), "inconsistent main decisions")
    return native


def offline_original(catalog, replay, name):
    """The reviewed catalog is authoritative, including for older proofs without a replay copy."""
    rows = [row for row in catalog["artifacts"] if row["name"] == name]
    require(len(rows) == 1, "missing or duplicate offline trial")
    item = rows[0]
    require(type(item["id"]) is int and item["id"] > 0 and re.fullmatch(r"sha256:[a-f0-9]{64}", item["digest"]),
            "invalid offline trial identity")
    pin = dict(artifact_id=item["id"], expires_at=item["expires_at"], sha256=item["digest"][7:])
    if "offline-trial" in replay["originals"]:
        copy = replay["originals"]["offline-trial"]
        require(type(copy["artifact_id"]) is int and all(copy[k] == v for k, v in pin.items()),
                "conflicting offline trial identity")
    return item


def original_run(ci, manifest, kind, facts, now, product_sdk, network_supply):
    proof = manifest[kind]
    source = proof["source"]
    run, attempt = source["run_id"], source["attempt"]
    require(all(re.fullmatch("[1-9][0-9]*", s) for s in (run, attempt)), "invalid run identity")
    folder = "ci/attempts/" + run + "-" + attempt + "/"

    def load(name):
        return checked(ci.parent / folder / name, manifest["evidence_inventory"][folder + name])

    record, jobs, catalog = (load(run + suffix + ".json") for suffix in ("", "-jobs", "-artifacts"))
    plan, gate = load("plan.json"), load("gate.json")
    qualifier = kind == "qualification_result"
    commit = source["commit"]
    replay = manifest["replays"][run]
    head = run_origin(manifest, qualifier, facts, source, plan, gate, replay, record, jobs)
    require(gate["status"] == proof["status"] == "pass" and proof["remote_pass"] is True
            and all(x["status"] == "pass" for x in gate["decisions"])
            and not gate["failures"] and not gate["unknown"] and not gate["workflow_orchestration_failure"]
            and len(gate["required"]) == gate["required_pass"] == proof["required"] == proof["passed"] > 0
            and all(d["status"] == "pass" for d in gate["required"]), "incomplete gate")
    if qualifier:
        require(type(manifest["qualification_run_id"]) is type(manifest["qualification_attempt"]) is int
                and run == str(manifest["qualification_run_id"]) and attempt == str(manifest["qualification_attempt"]),
                "qualification attempt changed")
        expected = check_qualification(plan, gate, commit, run, attempt)
    else:
        expected = main_receipts(plan, gate)
        require(type(manifest["main_run_id"]) is int and run == str(manifest["main_run_id"]), "not the original main push")
    require(datetime.fromisoformat(record["updated_at"].replace("Z", "+00:00")) <= now, "future run")
    supply = "m3-ubuntu-sdk" if qualifier else "portable-supply"
    paths = {}
    for role in ("verification-plan", "evidence-bundle", supply):
        item = replay["originals"][role]
        rows = [a for a in catalog["artifacts"] if a["id"] == item["artifact_id"]]
        require(len(rows) == 1, "missing original artifact")
        row = rows[0]
        name = f"{role}-{commit}-{attempt}"
        require(row["name"] == name and row["workflow_run"]["id"] == record["id"]
                and row["workflow_run"]["head_sha"] == head and row["expired"] is False and row["expires_at"] == item["expires_at"]
                and now < datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
                and type(row["size_in_bytes"]) is int
                and row["size_in_bytes"] == (ci / run / (name + ".zip")).stat().st_size
                and row["digest"] == "sha256:" + item["sha256"]
                and file_digest(ci / run / (name + ".zip")) == item["sha256"], "expired or wrong original")
        paths[role] = ci / run / (name + ".zip")
    if qualifier:
        name = f"offline-trial-{commit}-{attempt}"
        network = network_supply or ci / run / (name + ".zip")
        item = offline_original(catalog, replay, name)
        require(item["workflow_run"]["id"] == record["id"] and item["workflow_run"]["head_sha"] == head
                and item["expired"] is False and now < datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00"))
                and item["size_in_bytes"] == network.stat().st_size
                and item["digest"] == "sha256:" + file_digest(network), "wrong or expired original network kit")
        paths["offline-trial"] = network
    original_payload(paths, plan, gate, replay, dict(manifest["build_recipe"], sdk_version=manifest["sdk_version"]),
                     supply, expected, product_sdk, manifest)
    return int(run)


def inventory(manifest, admission, directory):
    version = manifest["release_version"][1:]
    product = "qaplet-" + version + ".zip"
    files = admission["publication_inputs"]
    expected = {"CHANGELOG.md", "RELEASE-NOTES.md", "SBOM.json", "SOURCES.json",
                "THIRD-PARTY-NOTICES.md", "npm-compatibility.csv", product,
                "desktop-starter-" + version + ".zip"} | desktop_inventory(manifest, admission)
    sdk = "qaplet-sdk-" + manifest["sdk_version"] + ".zip"
    require(set(manifest["attachments"]) == expected | {sdk, "README.md"}
            and manifest["attachments"][sdk] == manifest["sdk_sha256"], "wrong frozen inventory")
    require(set(files) == expected and {p.name for p in directory.iterdir()} == expected | {"SHA256SUMS"}
            and all(p.is_file() and not p.is_symlink() for p in directory.iterdir()),
            "wrong preview attachment list")
    require(files[product]["sha256"] == manifest["artifact_sha256"], "wrong product")
    for name, item in files.items():
        path = directory / name
        require(type(item["bytes"]) is int and path.stat().st_size == item["bytes"] > 0 and
                file_digest(path) == item["sha256"] == manifest["attachments"][name], "changed attachment")
    sums = directory / "SHA256SUMS"
    require(file_digest(sums) == admission["public_checksum_sha256"] and
            sorted(sums.read_text(encoding="utf-8").splitlines()) == sorted(i["sha256"] + "  " + k for k, i in files.items()),
            "checksum inventory mismatch")
    sbom = parse_evidence_json((directory / "SBOM.json").read_bytes())
    sources = parse_evidence_json((directory / "SOURCES.json").read_bytes())
    require(sbom["components"] and sbom["metadata"]["component"]["version"] == version
            and sources["qaplet"] == "https://github.com/moorefu/qaplet/tree/" + manifest["product_source_commit"]
            and sources["npm"] and sources["inputs"], "incomplete SBOM or sources")
    with zipfile.ZipFile(directory / product) as package:
        require(len(set(package.namelist())) == len(package.namelist()) and package.testzip() is None,
                "duplicate or corrupt product members")
        require(sha(package.read("README.md")) == manifest["attachments"]["README.md"], "wrong product README")
        licenses = manifest["license_inventory"]
        require(licenses["LICENSE"] and licenses["THIRD-PARTY-NOTICES.md"] == files["THIRD-PARTY-NOTICES.md"]["sha256"],
                "missing notices")
        for name, digest in licenses.items():
            require(sha(package.read(name)) == digest, "changed license")
        cli = package.read("qaplet.com")
        require(sha(cli) == manifest["programs"]["qaplet.com"], "changed CLI")
        return cli


def version_check(cli, version, target):
    windows = platform.system() == "Windows"
    require(platform.system() in {"Windows", "Linux"} and platform.machine().lower() in {"amd64", "x86_64"}
            and target == ("win-x64" if windows else "linux-x64"), "wrong execution platform")
    with tempfile.TemporaryDirectory(prefix="preview-smoke-") as folder:
        tool = Path(folder, "qaplet.com")
        tool.write_bytes(cli)
        tool.chmod(0o700)
        cmd = [str(tool)] if windows else ["bash", str(tool)]
        proc = subprocess.run([*cmd, "--version"], cwd=folder, capture_output=True, timeout=30)
        expected = f"qaplet {version[1:]} (Embed SDK ABI 1)\n".encode()
        require(proc.returncode == 0 and not proc.stderr and proc.stdout == expected
                and file_digest(tool) == sha(cli), "wrong product version")
        return sha(proc.stdout)


def cli_smoke(cli=None):
    """With no executable, independently reconstruct the expected record for the aggregate gate."""
    import qjb

    source = b'console.log("qaplet-preview-ok");\n'
    verified = b"verified 'app/main.mjs' (4 members, unsigned); static checks only, application not executed\n"
    ran = b"qaplet-preview-ok\n"
    with tempfile.TemporaryDirectory(prefix="preview-qjb-") as folder:
        root = Path(folder)
        app = root / "example"
        app.mkdir()
        entry = app / "main.mjs"
        entry.write_bytes(source)
        reference = root / "reference.qjb"
        qjb.pack(app, reference)
        expected = file_digest(reference)
        if cli is not None:
            tool = root / "qaplet.com"
            tool.write_bytes(cli)
            tool.chmod(0o700)
            command = [str(tool)] if platform.system() == "Windows" else ["bash", str(tool)]
            package = root / "preview.qjb"
            for args, output in ((["pack", "example", "-o", package.name], b""),
                                 (["verify", package.name], verified), (["run", package.name], ran)):
                proc = subprocess.run([*command, *args], cwd=root, capture_output=True, timeout=30,
                                      stdin=subprocess.DEVNULL)
                require(proc.returncode == 0 and not proc.stderr and proc.stdout == output
                        and file_digest(tool) == sha(cli) and file_digest(entry) == sha(source)
                        and file_digest(package) == expected, "preview CLI failed " + args[0])
        return dict(source=sha(source), package=expected, verify_stdout=sha(verified), run_stdout=sha(ran))


def evaluate(plan, target, root, pin, now, *, product_sdk=None, network_supply=None):
    return verify_inputs(plan, target, pin, now, root / "PREVIEW-ADMISSION.json",
                         root / "RELEASE-MANIFEST.json", root / "builder.py", root / "ci", root / "public",
                         product_sdk, network_supply)


def read_originals(plan, pin, now, approval_path, manifest_path, builder, originals, directory,
                   product_sdk=None, network_supply=None, *, before_tag=False):
    require(re.fullmatch("[0-9a-f]{64}", pin), "missing approval")
    approval = checked(approval_path, pin)
    manifest = checked(manifest_path, approval["original_release_manifest_sha256"])
    if manifest["release_commit"] == ALPHA3_COMMIT:
        from preview_history import ORIGINALS
        require(pin == ORIGINALS["v0.3.0-alpha.3"][3], "wrong historical admission")
    facts = tag_inputs(plan, approval, manifest, builder, before_tag=before_tag)
    product = product_sdk or originals.parent / "qaplet-sdk.zip"
    require(product.is_file() and not product.is_symlink(), "missing approved product SDK")
    payload = product.read_bytes()
    require(sha(payload) == approval["sdk_sha256"], "wrong approved product SDK")
    runs = [original_run(originals, manifest, kind, facts, now, payload, network_supply)
            for kind in ("qualification_result", "main_push")]
    require(all(type(approval[k]) is int for k in ("main_push_id", "qualification_run_id", "qualification_attempt"))
            and runs == [approval["qualification_run_id"], approval["main_push_id"]] and runs[0] != runs[1],
            "inconsistent event pair")
    cli = inventory(manifest, approval, directory)
    return approval, runs, cli


def verify_inputs(plan, target, pin, now, approval_path, manifest_path, builder, originals, directory,
                  product_sdk=None, network_supply=None):
    approval, runs, cli = read_originals(plan, pin, now, approval_path, manifest_path, builder, originals, directory,
                                         product_sdk, network_supply)
    output = version_check(cli, approval["release_version"], target)
    return dict(status="pass", cases=dict.fromkeys(CASES, "pass"), target=target, tag_source=plan["source"],
                plan_id=plan["plan_id"], admission_sha256=pin, release_ready=False, publish=False,
                route="verify_release_only", runs=runs, cli=sha(cli), version_stdout_sha256=output,
                cli_smoke=cli_smoke(cli), evidence=release_evidence(approval))


def release_evidence(approval):
    return dict(manifest=approval["original_release_manifest_sha256"],
                checksum=approval["public_checksum_sha256"], sbom=approval["publication_inputs"]["SBOM.json"]["sha256"],
                artifact=approval["artifact_sha256"], sdk=approval["sdk_sha256"])


def validate_receipt(raw, plan, target):
    # The aggregate runner gets its own immutable inputs. Never execute either supplied CLI here.
    pin = os.environ.get("QAPLET_PREVIEW_PIN", "")
    root = Path(os.environ["QAPLET_PREVIEW_ROOT"])
    try:
        approval, runs, cli = read_originals(plan, pin, datetime.now(timezone.utc), root / "PREVIEW-ADMISSION.json",
                                      root / "RELEASE-MANIFEST.json", root / "builder.py", root / "ci", root / "public")
    except (subprocess.SubprocessError, zipfile.BadZipFile) as error:
        raise ValueError("originals unavailable") from error
    require(raw["route"] == "verify_release_only" and raw["supplier"] == live_context(plan, target)
            and raw["evidence"] == release_evidence(approval), "preview source or inventory differs")
    compare_receipt(raw, plan, target, pin, runs, sha(cli))


def compare_receipt(raw, plan, target, pin, runs, cli):
    require(raw["status"] == "pass" and re.fullmatch("[0-9a-f]{64}", pin) and raw["admission_sha256"] == pin
            and raw["target"] == target and raw["tag_source"] == plan["source"]
            and raw["plan_id"] == plan["plan_id"] and raw["route"] == "verify_release_only"
            and raw["release_ready"] is raw["publish"] is False
            and raw["runs"] == runs and raw["cli"] == cli
            and len(raw["runs"]) == 2 and len(set(raw["runs"])) == 2
            and all(type(i) is int and i > 0 for i in raw["runs"])
            and re.fullmatch("[0-9a-f]{64}", raw["cli"])
            and raw["version_stdout_sha256"] == sha(("qaplet " + plan["source"]["ref"].removeprefix("refs/tags/v")
                                    + " (Embed SDK ABI 1)\n").encode())
            and raw.get("cli_smoke") == cli_smoke()
            and raw["cases"] == dict.fromkeys(CASES, "pass"), "unbound preview receipt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("verify",))
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--target", required=True, choices=("linux-x64", "win-x64"))
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    try:
        plan = parse_evidence_json(args.plan.read_bytes())
        supplier = live_context(plan, args.target)
        root = os.environ.get("QAPLET_PREVIEW_ROOT")
        require(root and Path(root).is_dir(), "preview originals not staged")
        result = evaluate(plan, args.target, Path(root), os.environ.get("QAPLET_PREVIEW_PIN", ""),
                          datetime.now(timezone.utc))
        result["supplier"] = supplier
    except (OSError, ValueError, AttributeError, KeyError, TypeError, subprocess.SubprocessError,
            zipfile.BadZipFile) as exc:
        result = dict(status="blocked", reason=str(exc), route="full_qualification_required",
                      release_ready=False, publish=False)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
