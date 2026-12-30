#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assemble a release candidate from an already verified evidence bundle."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import zipfile
from pathlib import Path

from build_ape import BuildError
from release_alpha import check_distribution
from release_checksums import ORIGINALS, LIBRARIES, DOCUMENTS, notice_inputs, rehearsal_notes, verify_rehearsal
from release_version import check_request, check_source
from version import ReleaseInput
from verification_lineage import ProducerManifest, _digest, build_lineage
from verification_model import SCHEMA_VERSION
from verification_plan import build_semantic_plan, matrix
from verification_qualification import supplements, check_core, check_windows_diagnostics
from workflow_support import parse_evidence_json, git_read, identity, workspace, write_json


def check_qualification(plan, evidence, commit, run_id, attempt):
    source = plan["source"]
    if (not all((commit, run_id, attempt, source["tree"], source["inputs"]))
            or (source["commit"], source["run_id"], source["attempt"]) != (commit, run_id, attempt)
            or source["repository"] != "moorefu/qaplet" or evidence["source"] != source):
        raise ValueError("qualification source, run or attempt differs")
    body = {key: value for key, value in plan.items() if key not in ("plan_id", "compatibility")}
    if plan["plan_id"] != _digest(body) or evidence["plan_id"] != plan["plan_id"]:
        raise ValueError("mismatched plan")
    if plan.get("platform_scope", "all") != "all":
        raise ValueError("Release requires all five native platforms")
    if (evidence.get("schema_version") != plan["schema_version"]
            or evidence.get("platform_scope") != plan.get("platform_scope")
            or evidence.get("not_selected", [] if "platform_scope" not in plan else None) != []
            or evidence.get("pending_requirements", []) != []):
        raise ValueError("Inconsistent gate version or platform scope")
    full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification", page_size=plan["page_size"]))
    # Require both originals even for a manual run without a recipe diff.
    if not {"reproducibility", "sdk_comparison", "offline_rebuild"} <= set(plan["artifacts"]):
        raise ValueError("complete qualification plan required, missing independent comparison")
    if any(plan[key] != full[key] for key in ("schema_version", "delivery_intent", "verification_level",
           "execution_mode", "gate_scope", "contracts", "targets", "workloads", "artifacts", "page_size")):
        raise ValueError("complete qualification plan required")
    receipts = {(row["target"], cid) for row in matrix(plan)["include"] for cid in row["contracts"]}
    extra = supplements()
    expected = receipts | {(target, cid) for cid, target, _, _ in extra}
    decisions = evidence["decisions"]
    mandatory = {item["id"] for item in plan["contracts"] if item["required"]}
    mandatory.update(cid for cid, *_ in extra)
    if (evidence["status"] != "pass" or evidence["gate_scope"] != "qualification"
            or evidence["conclusion"] != "verification_gate" or evidence["release_ready"] is not False
            or evidence["verification_level"] != plan["verification_level"] or evidence["classification_counts"] != {}
            or any(evidence[key] != [] for key in ("failures", "required_failures", "optional_failures",
                   "qualification_failures", "release_failures", "unknown", "not_implemented",
                   "workflow_orchestration_failure"))
            or len(decisions) != len(expected) or any(row["status"] != "pass" for row in decisions)
            or {(row["target"], row["contract_id"]) for row in decisions} != expected
            or any(row["required"] is not (row["contract_id"] in mandatory) for row in decisions)
            or evidence["required"] != [row for row in evidence["decisions"] if row["required"]]
            or evidence["required_pass"] != len(evidence["required"])):
        raise ValueError("incomplete or failed qualification decisions")
    return receipts


def check_rehearsal_run(args, run):
    # A PR's artifact head may differ from its tested merge. A main dispatch has only one SHA.
    if (run["repository"]["full_name"] != "moorefu/qaplet" or run["path"] != ".github/workflows/ci.yml"
            or run["repository"]["id"] != 1440808250 or run["workflow_id"] != 463757936
            or str(run["id"]) != args.run_id or str(run["run_attempt"]) != args.attempt
            or run["status"] != "completed" or run["conclusion"] != "success"
            or run["event"] != "workflow_dispatch" or run["head_branch"] != "main"
            or run["head_sha"] != args.commit):
        raise ValueError("successful manual qualification of the selected main commit required")
    if os.getenv("GITHUB_ACTIONS") == "true" and (
            os.getenv("GITHUB_EVENT_NAME") != "workflow_dispatch" or os.getenv("GITHUB_REF") != "refs/heads/main"
            or os.getenv("GITHUB_WORKFLOW_REF") != "moorefu/qaplet/.github/workflows/release.yml@refs/heads/main"
            or os.getenv("GITHUB_SHA") != args.commit or os.getenv("GITHUB_WORKFLOW_SHA") != args.commit):
        raise ValueError("release workflow must be dispatched from the qualified main commit")


def acquire(args, run):
    import ci_evidence
    from ci_m3_replay import select
    from evidence_m3_native_provider import SUPPLIES, catalogue_rows
    check_rehearsal_run(args, run)
    context = dict(repository=run["repository"]["full_name"], repository_id=run["repository"]["id"],
                   run_id=run["id"], attempt=run["run_attempt"], dispatch_event=True)
    head = dict(ref=run["head_branch"], sha=run["head_sha"])
    sdk_role, = (name for name in SUPPLIES if name.endswith("-sdk"))
    destinations = {f"{role}-{args.commit}-{args.attempt}": path
                    for role, path in (("evidence-bundle", args.plan.parent), (sdk_role, args.sdk),
                                       ("offline-trial", args.output.parent / "network"))}
    names = list(destinations)
    rows, _ = catalogue_rows(identity(args.catalog.resolve()), args.catalog.resolve().parent, unique_names=set(names))
    selected = select(context, head, rows, names)
    cache = Path(workspace(Path.cwd())["cache_root"]) / "downloads/ci"
    if cache.resolve() != cache:
        raise ValueError("archive cache is not physical")
    archives = {item["name"]: ci_evidence.acquire(item, cache, args.catalog, True) for item in selected}
    for name, path in archives.items():
        ci_evidence.unpack(path, destinations[name], 8 * 1024**3)
    return selected


def check_windows_originals(plan, root, producer_digest):
    from ci_network import replay_offline
    from input_lock import exact_hash

    def read(name):
        return parse_evidence_json((root / name).read_bytes())

    source = plan["source"]
    trial, receipt = read("isolated/offline.json"), read("windows/receipt.json")
    exact_hash(receipt["manifest"])
    if (receipt["trial"] is not None or receipt["host"] != "win-x64"
            or (receipt["commit"], receipt["run"], receipt["attempt"]) != (source["commit"], source["run_id"], source["attempt"])
            or receipt["manifest"] != read("hosted/receipt.json")["manifest"]):
        raise ValueError("Windows trial differs")
    replay = replay_offline(root / "isolated", source, plan["plan_id"], producer_digest,
                            trial["consumed_artifact_digest"])
    combined = receipt["profiles"]["combined"]
    if (trial != replay or replay["candidate_identity"]["profile"] != "combined"
            or replay["program_identity"]["qaplet-one.com"] != combined["installer/codec"]["images"]["combined/qaplet-one.com"]):
        raise ValueError("Windows trial originals differ")


def check_originals(plan, gate, root, supply, selected, pending):
    from verification_catalog import load_contracts
    from verification_evidence import _problem, _read_json_files, check_negatives, check_variants, replay_pages
    from verification_failure_inventory import build_inventory
    from verification_model import receipt_from_dict

    def read(name):
        return parse_evidence_json((root / name).read_bytes())

    contracts = load_contracts()
    for path, receipt in _read_json_files(root / "results"):
        if not receipt.get("contract_id") and not path.name.startswith(path.parent.name + "-"):
            continue
        receipt_from_dict(receipt)
        target, cid = receipt["target"], receipt["contract_id"]
        if ((target, cid) not in pending or receipt["status"] != "pass"
                or path != root / "results" / target / (target + "-" + cid.replace(".", "_") + ".json")):
            raise ValueError("unexpected qualification receipt")
        problem = _problem(plan, contracts[cid], target, receipt, supply, path.parent)
        if problem:
            raise ValueError(f"{target} {cid}: {problem}")
        pending.remove((target, cid))
    if pending:
        raise ValueError("missing qualification receipts: " + str(sorted(pending)))
    if read("failure-inventory.json") != build_inventory(gate, plan, root):
        raise ValueError("failure inventory differs from qualification")
    check_negatives(root, plan, supply)
    from verification_qualification import verify_fixtures
    verify_fixtures(read("results/linux-x64/_executions/linux-fixtures.json"), plan, supply)
    core = check_core(plan, root, None)
    check_variants(plan, root, supply.file_sha)
    replay_pages(plan, root, supply, core["page_variant_sha256"])
    sdk, = (item for item in selected if not item["name"].startswith("evidence-bundle-"))
    if core["sdk_archive"] != dict(name=sdk["name"], id=sdk["id"], sha256=sdk["archive"]["sha256"],
                                   size_bytes=sdk["archive"]["size_bytes"]):
        raise ValueError("SDK archive differs from qualification")
    check_windows_originals(plan, root, supply.file_sha)
    check_windows_diagnostics(plan, root)
    return core["dependencies"]


def candidate_documents(directory, artifacts, manifest, build, dependencies, facts):
    """Use the qualified distribution and its own locks, including the limits of libc attribution."""
    from release_version import ROOT
    source = manifest["source"]
    version = manifest["version"]
    lock = (ROOT / "toolchains/qaplet.lock.json").read_bytes()
    selection = parse_evidence_json(lock)["selection"]
    engine, compiler = selection["quickjs"], selection["cosmocc"]
    if (hashlib.sha256(lock).hexdigest() != source["inputs"] or build["input_lock"]["sha256"] != source["inputs"]
            or build["sdk_recipe"]["working_tree_dirty"] is not False
            or build["source"]["commit"] != engine["commit"] or dependencies["quickjs"]["commit"] != engine["commit"]
            or build["toolchain"]["archive"] != compiler["archive"] or dependencies["runtime_libc"]["archive"] != compiler["archive"]
            or build["portable_helpers"]["source"]["commit"] != selection["ape_helpers"]["commit"]):
        raise ValueError("Candidate inputs differ from qualification")
    recipe = {item["path"]: item for item in build["build"]["recipe_files"]}
    inputs = {}
    for name in ("node-url", "node-path", "cjs-module-lexer"):
        path = f"third_party/{name}/source.lock.json"
        raw = (ROOT / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != recipe[path]["sha256"]:
            raise ValueError("Source attribution differs from SDK recipe: " + name)
        inputs[name] = parse_evidence_json(raw)
    sources = dict(version=version, sdk_abi=facts["sdk_abi"], source=source, selection=selection,
                   files={"compat/matrix.json": {"sha256": facts["matrix_sha256"]}},
                   inputs=inputs, libc=dependencies["runtime_libc"], patches=dependencies["quickjs"]["patches"])
    write_json(directory / "SOURCES.json", sources)
    (directory / "RELEASE-NOTES.md").write_bytes(rehearsal_notes(source, version, facts["sdk_abi"]))
    write_json(directory / "provenance.json", dict(
        source=source, builder=build["ci"], recipe_sha256=build["sdk_recipe"]["sha256"],
        input_id=build["input_lock"]["input_id"], plan_id=manifest["plan_id"], gate_sha256=manifest["gate_sha256"],
        supply_sha256=manifest["supply_sha256"], qualification=manifest["originals"],
        subject=manifest["files"], signed=False, publish_authorized=False))
    notices = [f"Qaplet {version}\n", dependencies["runtime_libc"]["licensing"] + "\n"]
    licenses = {}
    for component, path, raw in notice_inputs(artifacts, source["commit"]):
        notices.extend((f"\n## {component}\n\n", raw.decode("utf-8"), "\n"))
        licenses[component] = dict(file=path, sha256=hashlib.sha256(raw).hexdigest())
    (directory / "THIRD-PARTY-NOTICES.txt").write_bytes("".join(notices).encode())
    write_json(directory / "LICENSES.json", dict(notices=licenses, libc=dependencies["runtime_libc"]["licensing"],
                                               redistribution_approved=False))

    def component(ref, name, digest, kind="library", revision=version, **properties):
        return {"bom-ref": ref, "type": kind, "name": name, "version": revision,
                "hashes": [{"alg": "SHA-256", "content": digest}],
                "properties": [{"name": "qaplet:" + key, "value": str(value)} for key, value in properties.items()]}

    abi = facts["sdk_abi"]
    product = component("qaplet", "Qaplet", manifest["files"]["qaplet.com"]["sha256"], "application", sdk_abi=abi,
                        source_commit=source["commit"], tree=source["tree"],
                        matrix_sha256=facts["matrix_sha256"], sources_sha256=identity(directory / "SOURCES.json")["sha256"])
    rows = [component("sdk" if role == "sdk_archive" else role, name, manifest["files"][name]["sha256"],
                      "file", **({"sdk_abi": abi} if role == "sdk_archive" else {})) for role, name in ORIGINALS]
    rows.extend(component(ref, path, identity(artifacts / path)["sha256"]) for ref, path in LIBRARIES.items())
    rows.append(component("quickjs", "QuickJS", engine["source_sha256"], revision=engine["commit"]))
    helper = selection["ape_helpers"]
    rows.append(component("ape-helpers", "APE helper inputs", helper["component_manifest_sha256"],
                          "file", helper["commit"], digest_scope="component manifest"))
    for lib in dependencies["runtime_libc"]["archives"]:
        rows.append(component(lib["path"], "libcosmo", lib["sha256"], revision=compiler["release"]["tag"]))
    rows.append(component("node-path", "node-path", inputs["node-path"]["files"]["path.js"]["sha256"],
                          revision=inputs["node-path"]["version"]))
    lexer = inputs["cjs-module-lexer"]
    rows.append(component(lexer["name"], lexer["name"], lexer["archive"]["sha256"], revision=lexer["version"]))
    for key, package in inputs["node-url"]["packages"].items():
        if package["manifest"]["name"] in ("whatwg-url", "tr46", "punycode"):
            rows.append(component(key, package["manifest"]["name"], package["archive_sha256"],
                                  revision=package["manifest"]["version"]))
    write_json(directory / "SBOM.json", dict(bomFormat="CycloneDX", specVersion="1.5", version=1,
                                           metadata=dict(component=product), components=rows))


def assemble(plan, gate, args, run, selected):
    pending = check_qualification(plan, gate, args.commit, args.run_id, args.attempt)
    if not args.rehearse:
        raise ValueError("independent release manifest evidence is required")
    source = plan["source"]
    repo = Path(__file__).resolve().parents[1]
    if (git_read(repo, "rev-parse", "HEAD").decode().strip() != args.commit or
            git_read(repo, "rev-parse", "HEAD^{tree}").decode().strip() != source["tree"]):
        raise ValueError("checkout differs from qualified source")
    check_rehearsal_run(args, run)
    if (plan.get("platform_scope") != "all" or source["event"] != run["event"]
            or source["ref"] != "refs/heads/main" or source["base"] != "" or source["head"] != args.commit
            or source["workflow"] != hashlib.sha256(git_read(repo, "show", "HEAD:.github/workflows/ci.yml")).hexdigest()
            or source["inputs"] != hashlib.sha256(git_read(repo, "show", "HEAD:toolchains/qaplet.lock.json")).hexdigest()):
        raise ValueError("five-platform qualification plan differs from the selected main source")
    facts = check_source()
    if facts["version"] != args.version:
        raise ValueError("version differs from checkout")
    supply = ProducerManifest(args.plan.parent / "hosted/manifest.json", args.commit, plan["plan_id"])
    supply.verify_plan(plan)
    lineage = parse_evidence_json((args.plan.parent / "lineage.json").read_bytes())
    replay = build_lineage(plan, args.plan.parent / "results/linux-x64", supply)
    if lineage != replay or replay["all_checks_pass"] is not True or replay["required_checks_pass"] is not True:
        raise ValueError("independent producer lineage differs")
    from verification_product import readback
    network = args.output.parent / "network"
    product_name = f"offline-trial-{args.commit}-{args.attempt}"
    product_archive, = (item for item in selected if item["name"] == product_name)
    retained = [item for item in selected if item["name"] != product_name]
    dependencies = check_originals(plan, gate, args.plan.parent, supply, retained, pending)
    product = readback(supply, plan["targets"], args.plan.parent / "results", network / "combined")
    windows = parse_evidence_json((args.plan.parent / "windows/receipt.json").read_bytes())
    if (windows["manifest"] != identity(network / "manifest.json")["sha256"]
            or windows["profiles"]["combined"]["installer/codec"]["images"]["combined/qaplet-one.com"]
            != product["inputs"]["qaplet-one.com"]):
        raise ValueError("Product differs from the original Windows qualification")
    product["archive"] = product_archive
    raw = (args.sdk / "build.json").read_bytes()
    build = parse_evidence_json(raw)
    ci = build["ci"]
    if (build["status"] != "pass" or build["sdk_recipe"]["git_commit"] != args.commit
            or (ci["commit"], ci["run_id"], ci["run_attempt"]) != (args.commit, args.run_id, args.attempt)):
        raise ValueError("SDK producer differs from qualification")
    if build["sdk"]["abi_version"] != facts["sdk_abi"]:
        raise ValueError("SDK producer ABI differs from public header")
    check_distribution(build, args.sdk / "artifacts", facts)
    supply.verify_inputs([dict(path="sdk/build.json", sha256=hashlib.sha256(raw).hexdigest(),
                               size_bytes=len(raw)),
                          *(dict(path="sdk/artifacts/" + name, **facts[role]) for role, name in ORIGINALS)])
    manifest = dict(schema_version=SCHEMA_VERSION, artifact_kind="rehearsal", profile="embed-sdk",
                    version=args.version, source=plan["source"], plan_id=plan["plan_id"], gate_sha256=_digest(gate),
                    supply_sha256=supply.file_sha, files={name: facts[role] for role, name in ORIGINALS},
                    sdk_abi=facts["sdk_abi"], originals=selected, qualified_product=product, release_ready=False, publish_authorized=False)
    for _, name in ORIGINALS:
        shutil.copyfile(args.sdk / "artifacts" / name, args.output / name)
    candidate_documents(args.output, args.sdk / "artifacts", manifest, build, dependencies, facts)
    manifest["documents"] = {name: {k: v for k, v in identity(args.output / name).items() if k != "path"}
                             for name in DOCUMENTS}
    manifest["manifest_sha256"] = _digest(manifest)
    write_json(args.output / "manifest.json", manifest)
    members = {**manifest["files"], **manifest["documents"], "manifest.json": identity(args.output / "manifest.json")}
    (args.output / "SHA256SUMS").write_bytes("".join(
        f"{item['sha256']}  {name}\n" for name, item in members.items()).encode("ascii"))
    verify_rehearsal(args.output, args.sdk, gate, selected, supply.file_sha, product)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("operation", choices=("assemble",))
    parser.add_argument("--rehearse", action="store_true", help="Check the supplied SDK without release admission")
    parser.add_argument("--version", action=ReleaseInput, required=True)
    parser.add_argument("--tag", action=ReleaseInput, help="Optional proposed v-prefixed tag")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--commit", action=ReleaseInput, required=True)
    parser.add_argument("--run-id", action=ReleaseInput, required=True)
    parser.add_argument("--attempt", action=ReleaseInput, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    # A failed attempt must not replace an earlier inventory or any selected input.
    report = args.output.with_name(args.output.name + "-assembly.json")
    try:
        if report.exists() or report.is_symlink():
            raise FileExistsError(f"Existing assembly report: {report}")
        args.output.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        print(json.dumps(dict(status="fail", reason=str(error))))
        return 1
    try:
        if not args.rehearse:
            raise ValueError("independent release manifest evidence is required")
        check_request(args.version, args.commit, args.tag, ref=os.getenv("GITHUB_REF", ""),
                      sha=os.getenv("GITHUB_SHA", ""))
        args.sdk = args.output.parent / "sdk"
        args.plan = args.output.parent / "bundle/plan.json"
        run = parse_evidence_json(args.run.read_bytes())
        selected = acquire(args, run)
        plan = parse_evidence_json(args.plan.read_bytes())
        gate = parse_evidence_json(args.plan.with_name("gate.json").read_bytes())
        manifest = assemble(plan, gate, args, run, selected)
        result = dict(status="pass", artifact_kind=manifest["artifact_kind"], release_ready=False, publish_authorized=False,
                      checksums_sha256=identity(args.output / "SHA256SUMS")["sha256"],
                      manifest_sha256=manifest["manifest_sha256"])
        write_json(report, result, exclusive=True)
        print(json.dumps(result))
        return 0
    except (BuildError, OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile) as error:
        result = {"status": "fail", "reason": str(error)}
        write_json(report, result, exclusive=True)
        print(json.dumps(result))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
