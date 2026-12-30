#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Emit or check SHA256SUMS for three originals from a pinned local Alpha supply."""
import argparse
import json
from pathlib import Path, PureWindowsPath
import sys

from evidence_m3_native_provider import checked_identity, positive, require, selected_file
import input_lock
from release_alpha import TARGET
import sdk
from workflow_support import identity, parse_evidence_json

ORIGINALS = (("cli", "qaplet.com"), ("sdk_archive", "qaplet-sdk.zip"), ("loader", "ape-aarch64.elf"))
LIBRARIES = {"lib-x86_64": "sdk/lib/libqaplet.a", "lib-aarch64": "sdk/lib/.aarch64/libqaplet.a"}
NOTICES = {"Qaplet": "sdk/LICENSE", "QuickJS": "sdk/QUICKJS-LICENSE",
           "cjs-module-lexer": "sdk/CJS-MODULE-LEXER-LICENSE", "Node path": "sdk/NODE-PATH-LICENSE",
           "URL and Unicode": "sdk/NODE-URL-NOTICES.txt", "APE": "ape-helper-notices/LICENSE",
           "HACL": "ape-helper-notices/HACL-LICENSE.txt"}
DOCUMENTS = ("SOURCES.json", "SBOM.json", "THIRD-PARTY-NOTICES.txt", "LICENSES.json", "provenance.json",
             "RELEASE-NOTES.md")

# Retain the original file headers and terms as references. Their inclusion cannot
# establish which prebuilt libc objects correspond to which upstream sources.
REFERENCES = ("Acorn", "Node-path", "QuickJS-headers", "APE-headers", "Cosmopolitan-notices", "Apache-2.0",
              "Sun-math-reference", "demangle-BSD2", "qsort-BSD3", "atan2-Sun-FreeBSD",
              "LICENSE.freebsd", "LICENSE.chromium", "zlib-LICENSE")


def notice_inputs(artifacts, commit):
    from release_version import ROOT
    from workflow_support import git_read
    for component, path in NOTICES.items():
        yield component, path, (artifacts / path).read_bytes()
    for name in REFERENCES:
        path = f"docs/releases/v0.1.0-alpha.1/licenses/{name}.txt"
        yield "Reference " + name, path, git_read(ROOT, "show", commit + ":" + path)


def rehearsal_notes(source, version, abi):
    return (f"# Qaplet v{version} · Embed SDK rehearsal\n\n"
            f"Commit `{source['commit']}`, qualification {source['run_id']} attempt {source['attempt']}. "
            "Internal verification only. Publication and redistribution review remain pending.\n\n"
            f"Expect `qaplet {version} (Embed SDK ABI {abi})` from `qaplet.com --version`. "
            "The default SDK ZIP includes x86_64 and AArch64 static libraries. "
            "Keep the Linux ARM64 loader ape-aarch64.elf with the original files. "
            "Installer is disabled. The application kit and Onedir examples require separate validation.\n\n"
            "Compare SHA256SUMS with its independently retained digest before checking the ten files. "
            "The provenance is unsigned. Keep LICENSES.json, THIRD-PARTY-NOTICES.txt, SOURCES.json and "
            "SBOM.json together. Exact prebuilt libc and zlib source correspondence remains unproven. "
            "For rollback restore the previous complete kit.\n").encode()


def check_dependencies(components, sources, dependencies):
    inputs, selection = sources["inputs"], sources["selection"]
    require(sources["libc"] == dependencies["runtime_libc"] and
            sources["patches"] == dependencies["quickjs"]["patches"], "Unqualified library or patch list")
    engine, helper = selection["quickjs"], selection["ape_helpers"]
    lexer, node = inputs["cjs-module-lexer"], inputs["node-path"]
    expected = {
        "quickjs": ("QuickJS", engine["commit"], engine["source_sha256"]),
        "ape-helpers": ("APE helper inputs", helper["commit"], helper["component_manifest_sha256"]),
        "node-path": ("node-path", node["version"], node["files"]["path.js"]["sha256"]),
        lexer["name"]: (lexer["name"], lexer["version"], lexer["archive"]["sha256"]),
    }
    for lib in sources["libc"]["archives"]:
        expected[lib["path"]] = ("libcosmo", selection["cosmocc"]["release"]["tag"], lib["sha256"])
    for key, package in inputs["node-url"]["packages"].items():
        meta = package["manifest"]
        if meta["name"] in ("whatwg-url", "tr46", "punycode"):
            expected[key] = (meta["name"], meta["version"], package["archive_sha256"])
    require(set(components) == {"cli", "sdk", "loader", *LIBRARIES, *expected}, "Unexpected SBOM inventory")
    for key, (name, version, digest) in expected.items():
        item = components[key]
        require(item["name"] == name and item["version"] == version and
                item["hashes"] == [{"alg": "SHA-256", "content": digest}], "SBOM dependency differs: " + key)


def verify_rehearsal(directory, supplier, gate, selected, supply_sha, product):
    """Read back the on-disk inventory against the three original files and public ABI."""
    from release_version import ROOT, check_sbom, check_source
    from verification_model import SCHEMA_VERSION
    require({p.name for p in directory.iterdir()} == {name for _, name in ORIGINALS}
            | set(DOCUMENTS) | {"manifest.json", "SHA256SUMS"}, "Unexpected candidate inventory")
    for path in directory.iterdir():
        selected_file(str(path), Path.cwd())
    raw = (directory / "manifest.json").read_bytes()
    record = parse_evidence_json(raw)
    if record["manifest_sha256"] != input_lock.sha(json.dumps(
            {key: value for key, value in record.items() if key != "manifest_sha256"},
            sort_keys=True, separators=(",", ":")).encode()):
        raise ValueError("Rehearsal inventory digest differs")
    package = parse_evidence_json((supplier / "artifacts/sdk/manifest.json").read_bytes())
    require(set(record) == {"schema_version", "artifact_kind", "profile", "release_ready", "publish_authorized",
                            "plan_id", "source", "originals", "gate_sha256", "supply_sha256", "version",
                            "sdk_abi", "documents", "files", "manifest_sha256", "qualified_product"}
            and record["qualified_product"] == product and product["version"] == package["version"]
            and record["schema_version"] == SCHEMA_VERSION
            and record["artifact_kind"] == "rehearsal" and record["profile"] == "embed-sdk" and record["release_ready"] is False
            and record["source"] == gate["source"] and record["originals"] == selected
            and record["plan_id"] == gate["plan_id"] and record["supply_sha256"] == supply_sha
            and record["gate_sha256"] == input_lock.sha(json.dumps(gate, sort_keys=True, separators=(",", ":")).encode())
            and record["version"] == package["version"] == sdk.PACKAGE_VERSION
            and type(record["sdk_abi"]) is int and record["sdk_abi"] == package["abi_version"] == sdk.RUNTIME_METADATA["abi_version"]
            and record["publish_authorized"] is False and set(record["documents"]) == set(DOCUMENTS)
            and set(record["files"]) == {name for _, name in ORIGINALS}, "Wrong rehearsal identity or ABI")
    require((directory / "RELEASE-NOTES.md").read_bytes() ==
            rehearsal_notes(gate["source"], package["version"], package["abi_version"]), "Incorrect release notes")
    lines = []
    for _, name in ORIGINALS:
        actual = checked_identity(supplier / "artifacts" / name, record["files"][name])
        checked_identity(directory / name, actual)
        lines.append(f"{actual['sha256']}  {name}\n")
    for name in DOCUMENTS:
        actual = checked_identity(directory / name, record["documents"][name])
        lines.append(f"{actual['sha256']}  {name}\n")
    lines.append(f"{input_lock.sha(raw)}  manifest.json\n")
    require((directory / "SHA256SUMS").read_bytes() == "".join(lines).encode("ascii"),
            "Rehearsal checksums differ from originals")
    sbom, sources = check_sbom(directory, check_source(), ("cli", "sdk", "loader", *LIBRARIES))
    product = sbom["metadata"]["component"]
    require(sbom["bomFormat"] == "CycloneDX" and sbom["specVersion"] == "1.5" and sbom["version"] == 1
            and product["bom-ref"] == "qaplet" and product["hashes"] == [
                {"alg": "SHA-256", "content": record["files"]["qaplet.com"]["sha256"]}],
            "Wrong SBOM or product digest")
    components = {item["bom-ref"]: item for item in sbom["components"]}
    require(len(components) == len(sbom["components"]) and sources["selection"]["cosmocc"]["archive"] ==
            package["toolchain_archive"] and sources["selection"]["quickjs"]["commit"] == package["engine"]["commit"],
            "Candidate component identities differ")
    for ref, name in (*ORIGINALS, *LIBRARIES.items()):
        item = components["sdk" if ref == "sdk_archive" else ref]
        digest = record["files"][name]["sha256"] if name in record["files"] else identity(supplier / "artifacts" / name)["sha256"]
        require(item["name"] == name and item["hashes"] == [{"alg": "SHA-256", "content": digest}],
                "SBOM differs from " + name)
    lock = (ROOT / "toolchains/qaplet.lock.json").read_bytes()
    require(input_lock.sha(lock) == gate["source"]["inputs"] and
            sources["selection"] == parse_evidence_json(lock)["selection"], "Wrong source selection")
    require(sources["inputs"] == {name: parse_evidence_json((ROOT / "third_party" / name / "source.lock.json").read_bytes())
                                  for name in ("node-url", "node-path", "cjs-module-lexer")}, "Wrong source inventory")
    core = parse_evidence_json((supplier.parent / "bundle/core.json").read_bytes())["core"]
    check_dependencies(components, sources, core["dependencies"])
    build = parse_evidence_json((supplier / "build.json").read_bytes())
    provenance = parse_evidence_json((directory / "provenance.json").read_bytes())
    require(sources["source"] == provenance["source"] == gate["source"] and provenance["qualification"] == selected
            and provenance["subject"] == record["files"] and provenance["signed"] is False
            and provenance["builder"] == build["ci"]
            and provenance["publish_authorized"] is False and provenance["input_id"] == package["input_id"]
            and provenance["recipe_sha256"] == package["sdk_recipe_id"]
            and all(provenance[key] == record[key] for key in ("plan_id", "gate_sha256", "supply_sha256")),
            "Candidate provenance mismatch")
    licenses = parse_evidence_json((directory / "LICENSES.json").read_bytes())
    notices = (directory / "THIRD-PARTY-NOTICES.txt").read_bytes()
    require(licenses["redistribution_approved"] is False and licenses["libc"] == sources["libc"]["licensing"]
            and len(licenses["notices"]) == len(NOTICES) + len(REFERENCES), "Wrong license inventory")
    for component, path, original in notice_inputs(supplier / "artifacts", gate["source"]["commit"]):
        require(original.strip() and original in notices and licenses["notices"][component] ==
                dict(file=path, sha256=input_lock.sha(original)), "Wrong license or attribution: " + component)


def read_supply(report, digest, source_commit):
    input_lock.exact_hash(source_commit, 40)
    input_lock.exact_hash(digest)
    raw = selected_file(report, Path.cwd()).read_bytes()
    require(input_lock.sha(raw) == digest, "Alpha supply report SHA-256 differs from selection")
    supply = parse_evidence_json(raw)
    require(isinstance(supply, dict) and supply["scope"] == "alpha-sdk-supply"
            and supply["status"] == supply["supply_status"] == "pass"
            and supply["preview_ready"] is False and supply["release_ready"] is False
            and supply["signed_attestation"] is False, "Expected a successful internal Alpha supply check")
    ci = supply["producer_ci"]
    require(supply["source_commit"] == source_commit and (ci is None or ci["commit"] == source_commit),
            "Alpha supply commit differs from selection")

    # The report pin binds the original producer and evaluator, which may predate this checkout.
    for key in ("build_sha256", "recipe_sha256", "build_recipe_sha256"):
        input_lock.exact_hash(supply[key])
    evaluator = supply["evaluator"]
    input_lock.exact_hash(evaluator["sha256"])
    require(positive(evaluator["size_bytes"]) and PureWindowsPath(evaluator["path"]).name == "release_alpha.py",
            "Unexpected Alpha supply evaluator")
    locked = input_lock.consume_identity(supply, {})
    require(not locked.validation, "Expected pinned Alpha inputs")
    require(supply["libc_source"] == locked.component("cosmocc")["libc_source"]["status"],
            "Alpha libc source claim differs from the pinned toolchain")
    # The locked recipe establishes required inputs, not the producer's actual depfiles.
    require(supply["producer_depfiles"] == "unproven"
            and supply["required_helper_inputs"]["basis"] == "locked-recipe-depfiles",
            "Unexpected Alpha depfile evidence claim")
    runtime = sdk.runtime_identity()
    abi = sdk.RUNTIME_METADATA["abi_version"]
    require(supply["version"] == supply["target_version"] == runtime["version"] == TARGET
            and supply["matrix_sha256"] == runtime["matrix_sha256"]
            and type(supply["sdk_abi"]) is int and supply["sdk_abi"] == abi
            and supply["cli_version_contract"] == f"qaplet {TARGET} (Embed SDK ABI {abi})\n"
            and supply["cli"] == supply["executables"]["qaplet"], "Inconsistent Alpha Runtime or SDK identity")
    return supply


def checksums(args):
    supply = read_supply(args.supply_report, args.supply_sha256, args.source_commit)
    paths = {role: selected_file(getattr(args, role), Path.cwd(), basename=name) for role, name in ORIGINALS}
    require(len({path.parent for path in paths.values()}) == 1, "Select the three originals from one directory")
    lines = []
    for role, path in paths.items():
        expected = supply[role]
        require(isinstance(expected, dict) and set(expected) == {"sha256", "size_bytes"},
                "Invalid Alpha file identity: " + path.name)
        actual = checked_identity(path, expected)
        lines.append(f"{actual['sha256']}  {path.name}\n")
    return "".join(lines).encode("ascii")


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "select exactly once")
        setattr(namespace, self.dest, values)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source-commit", action=Once, required=True, help="Full selected product commit")
    parser.add_argument("--supply-report", action=Once, required=True, help="Original successful release_alpha.py JSON")
    parser.add_argument("--supply-sha256", action=Once, required=True, help="Independently retained report SHA-256")
    for role, name in ORIGINALS:
        parser.add_argument(role, metavar=name)
    parser.add_argument("--check", action=Once, metavar="SHA256SUMS", help="Verify an existing manifest")
    args = parser.parse_args()
    try:
        expected = checksums(args)
        if args.check is None:
            sys.stdout.buffer.write(expected)
        else:
            # Never interpret names from the supplied manifest as paths.
            manifest = selected_file(args.check, Path.cwd(), basename="SHA256SUMS")
            with manifest.open("rb") as stream:
                require(stream.read(len(expected) + 1) == expected, "SHA256SUMS differs from selected originals")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Checksum verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
