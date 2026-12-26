import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import time

from build_ape import BuildError
from evidence_m3_native_provider import checked_identity, require
from workflow_support import identity, read_json, write_json


ENDURANCE = ("single-lifecycle", "mixed")
PUBLIC = ("public", "checkpoint", "mixed-c")
PLATFORM = {"tty": "sdk", "platform-product": "product", "platform-oracle": "oracle"}
DIFFERENTIAL = ("public", "signed-node")


@contextmanager
def timed(timings, name):
    start = time.monotonic()
    try:
        yield
    finally:
        timings[name] = round(time.monotonic() - start, 6)


def run(root, *arguments):
    environment = {key: value for key, value in os.environ.items() if key not in ("GITHUB_TOKEN", "GH_TOKEN")}
    subprocess.run([sys.executable, "-B", *map(str, arguments)], cwd=root, check=True,
                   env=environment, stdin=subprocess.DEVNULL)


def check_supply(supply, acquisition, npm):
    lineage = read_json(supply / "lineage.json")
    supplier = supply / "sdk/build.json"
    checked_identity(supplier, lineage["supplier"])
    producer = read_json(supplier)
    source = lineage["source"]
    require(lineage["schema"] == "qaplet-m3-ci-supply.v1" and lineage["status"] == "pass"
            and re.fullmatch("[0-9a-f]{40}", source) and producer["sdk_recipe"]["git_commit"] == source
            and producer["ci"]["commit"] == source and producer["controlled_probe"] is False,
            "Expected a frozen hosted Ubuntu supply")
    require(acquisition["status"] == "pass" and all(
        producer["ci"][key] == acquisition["ci"][key] for key in ("commit", "run_id", "run_attempt"))
        and all(re.fullmatch("[1-9][0-9]*", producer["ci"][key]) for key in ("run_id", "run_attempt")),
        "Node acquisition differs from the Ubuntu run or attempt")
    require(npm["status"] == "pass" and npm["command"] == "fetch" and npm["source_commit"] == source,
            "npm acquisition differs from the Ubuntu source")
    return source


def oracle_inputs(root, staged, output, acquisition):
    lock = read_json(root / "toolchains/node-oracle.lock.json")
    target = lock["targets"]["linux-arm64"]
    require(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", lock["version"])
            and target["archive"] == f"node-{lock['version']}-linux-arm64.tar.xz", "Invalid Node cache layout")
    cache = staged / "m3-oracle-inputs/.cache/node-oracle" / lock["version"]
    receipt = staged / "m3-oracle-inputs/out/m3-ci/oracle"
    signature = acquisition["signature"]
    checked_identity(receipt / "release-key.gpg", signature["keyring"])
    for stream in ("stdout", "stderr"):
        checked_identity(receipt / f"acquisition-raw/signature.{stream}.log", signature["command"]["logs"][stream])
    if not (cache / "executables/linux-arm64/node").exists():
        local = output / "node-oracle" / lock["version"]
        local.mkdir(parents=True)
        for name in ("SHASUMS256.txt", "SHASUMS256.txt.sig", target["archive"]):
            shutil.copyfile(cache / name, local / name)
        cache = local
    return cache


def observer_inputs(runtime, libraries):
    yield runtime["bundle"]
    yield from runtime["packages"]
    yield from libraries["members"]
    for package in libraries["packages"].values():
        yield package["archive"]
    for metadata in (*runtime["metadata"], libraries["metadata"]):
        yield metadata["release"]
        yield metadata["index"]


def path_mappings(cache, support, oracle, acquisition, runtime, libraries):
    script = PurePosixPath(runtime["source"]["path"])
    require(script.name == "45-arm64-python.py", "Invalid Python observer source")
    checked_identity(support / script.name, runtime["source"])
    mappings = {}

    def bind(original, local):
        require(original.is_absolute() and ".." not in original.parts and original != PurePosixPath("/")
                and mappings.setdefault(str(original), local) == local, "Invalid or conflicting input mapping")

    bind(script.parent, support)
    for record in (acquisition["checksums"], acquisition["signature"]["original"]):
        bind(PurePosixPath(record["path"]).parent, oracle)
    for record in observer_inputs(runtime, libraries):
        original = PurePosixPath(record["path"])
        prefix = original.parent.parent
        require(".." not in original.parts and prefix.parts[-2:] == (".cache", "guests"),
                "Unexpected guest input path")
        bind(prefix, cache)
        checked_identity(cache / original.parent.name / original.name, record)
    return {"path_mappings": [{"source": source, "root": str(local)} for source, local in mappings.items()]}


def exports(supply, oracle, acquisition, inputs, paths):
    node = "scripts/m3_guest_node.py"
    product = ["--supplier", supply / "sdk/build.json", "--distribution", supply / "sdk/artifacts"]
    hosted = [*product, "--hosted-lineage", supply / "lineage.json"]
    for lane in ENDURANCE:
        yield lane, [node, "export-endurance", *product, "--endurance", supply / "endurance/report.json", "--lane", lane]
    yield "public", [node, "export-contracts", *hosted, "--example-report", supply / "relocated/build.json",
                     "--example-host", supply / "relocated/artifacts/qaplet-node-example.com"]
    for lane, profile, folder in (("checkpoint", "checkpoint", "checkpoint-c"), ("mixed-c", "mixed", "resource-termination-c")):
        yield lane, ["scripts/m3_guest_node_resources.py", "export", *hosted, "--profile", profile,
                     "--host", supply / folder / "build.json"]
    signed = ["--oracle-cache", oracle, "--oracle-acquisition", acquisition,
              "--oracle-libraries", inputs["oracle_libraries"]["path"], "--paths", paths]
    yield "signed-node", [node, "export-oracle", *signed]
    for lane, side in PLATFORM.items():
        args = [*hosted, "--tty-host", supply / "tty-c/build.json"] if side == "sdk" else product
        yield lane, ["scripts/m3_guest_node_platform.py", "export", "--side", side, *args, *signed,
                     "--npm-cache", inputs["npm_cache"], "--npm-report", inputs["npm_report"]["path"],
                     "--python-report", inputs["python_report"]["path"]]


def platform_manifest(manifest, bundle, inputs, supply):
    exported = read_json(manifest.with_name("export.json"))
    distribution = supply / "sdk/artifacts"
    originals = {
        "/payload/platform/apps.tar.gz": manifest.parent / "apps.tar.gz",
        "/payload/platform/python.tar.gz": Path(inputs["python_cache"]) / PurePosixPath(bundle["path"]).name,
        "/payload/ape-aarch64.elf": distribution / "ape-aarch64.elf",
        "/payload/sdk-dist/qaplet.com": distribution / "qaplet.com",
        "/payload/compat/matrix.json": distribution / "sdk/compat/matrix.json",
        "/payload/platform/qaplet-node-tty.com": supply / "tty-c/artifacts/qaplet-node-tty.com",
        "/payload/platform/tty-sdk.mjs": supply / "tty-c/inputs/sdk/node-tty/tty-sdk.mjs",
        "/payload/platform/sdk-terminal-held.mjs": distribution / "sdk/node-readline/sdk-terminal-held.mjs",
        "/payload/oracle-node": Path(inputs["oracle_cache"]) / "executables/linux-arm64/node",
    }
    for item in exported["files"]:
        name = item["guest_path"]
        if name.startswith("/payload/oracle-libs/"):
            originals[name] = Path(inputs["oracle_library_cache"]) / PurePosixPath(name).name
        if name in originals:
            item.update(checked_identity(originals[name], item))
    write_json(manifest, exported, exclusive=True)


PAGE_PROBES = ("stdio", "process", "tty", "waker")


def delta_commands():
    import m2_guest_cli_matrix as cli
    import pages64k
    import sdk_guest
    from core_gate import unique

    commands = pages64k.guest_commands()
    commands.append({"case_id": "m2-stdio.pipe.backpressure",
                     "argv": [cli.LOADER, "/payload/m2-stdio.com", "--page-backpressure"],
                     "expected_exit_code": 0, "expected_stderr": ""})
    commands.append(unique(sdk_guest.catalog(65536))["qaplet-host.m2-process-js-partial"])
    signals = unique(cli.catalog())
    for signal in ("SIGINT", "SIGTERM"):
        for mode in ("output", "help"):
            name = f"m2-cli.signal.{signal}.{mode}"
            # Neither route starts the separate queue/strong signal helper.
            commands.append({"case_id": name, "expected_exit_code": 0, "expected_stderr": "",
                             "argv": ["/payload/m2-guest-capture.sh", *cli.invocation(signals[name])]})
    commands.append(unique(sdk_guest.catalog(65536))["qaplet-host.facts"])
    for probe in PAGE_PROBES:
        commands.append(dict(case_id=f"m2-{probe}.facts", argv=[cli.LOADER, f"/payload/m2-{probe}.com", "--facts"],
                             expected_exit_code=0, expected_stderr=""))
    for probe in ("hello", "quickjs-eval", "native-io"):
        args = [] if probe == "hello" else ["--facts"]
        commands.append(dict(case_id=probe + ".facts", argv=[cli.LOADER, f"/payload/{probe}.com", *args],
                             expected_exit_code=0, expected_stderr=""))
    return commands


def page_images(page_size):
    images = {"core/artifacts/hello.com", "core/artifacts/quickjs-eval.com", "io/artifacts/native-io.com"}
    if page_size == 4096:
        return images | {"loaders/ape-aarch64.elf"}
    require(page_size == 65536, "Unsupported page size")
    return images | {"sdk/artifacts/" + name for name in ("ape-aarch64.elf", "qaplet.com", "qaplet-host.com")} | {
        "pages64k/artifacts/pages64k.com", "cli/artifacts/sdk-guest-cli.com",
        *(f"m2-probes/{name}/artifacts/m2-{name}.com" for name in PAGE_PROBES)}


def page_reports(page_size):
    groups = ["core", "io"]
    if page_size == 65536:
        groups.extend(("sdk", "pages64k", "cli", *("m2-probes/" + key for key in PAGE_PROBES)))
    return {name: name + ("/build.json" if name == "sdk" else "/build-info.json") for name in groups}


def page_files(page_size, manifest):
    paths = page_images(page_size) | set(page_reports(page_size).values()) | {"manifest.json"}
    if page_size == 4096:
        return paths | {"loaders/helpers.json", *(f"core/artifacts/{name}.{suffix}" for name in
                        ("hello", "quickjs-eval") for suffix in ("com.dbg", "aarch64.elf"))}
    logs = {name for name in manifest.files if re.fullmatch(
        r"pages64k/evidence/[0-9a-f-]{36}/pages64k-native-wrong-environment\.std(out|err)\.log", name)}
    require(len(logs) == 2, "Missing or ambiguous native refusal logs")
    return paths | logs


def page_evidence(supply, plan):
    from core_gate import Evidence
    original = PurePosixPath(read_json(supply / "pages64k/build-info.json")["artifacts"][0]["path"])
    base = "out/m3-ci/supply" if "evidence_bundle" in plan["artifacts"] else "out/verification/portable_supply"
    require(original.is_absolute() and ".." not in original.parts and
            original.parts[-6:] == PurePosixPath(base, "pages64k/artifacts/pages64k.com").parts,
            "Unexpected original page probe location")
    return Evidence(dict(path_mappings=[dict(source=str(original.parents[2]), root=str(supply))]), supply)


def audit_probe(evidence, row):
    from m2_guest_cli_matrix import verify_artifact

    artifact, = row["artifacts"]
    verify_artifact(evidence, artifact)
    negative = row["negative_cases"][0]["command"] if row["report_kind"] == "pages64k-build" else None
    for command in row["commands"]:
        evidence.command(command, 1 if command == negative else 0)


def verify_page_supply(supply, page_size, manifest):
    expected = page_files(page_size, manifest)
    actual = {path.relative_to(supply).as_posix() for path in supply.rglob("*") if path.is_file()}
    require(actual == expected, "Page supply has missing or unexpected files")
    manifest.verify_inputs([dict(identity(supply / name), path=name) for name in expected])


def stage_page_supply(supply, output, plan, page_size, expected):
    """Check full producer originals before copying only the boot and replay inputs."""
    import sdk_guest
    from foundation import ROOT
    from verification_lineage import ProducerManifest

    supply, output = supply.resolve(), output.resolve()
    require(not output.is_relative_to(supply) and plan["page_size"] == page_size
            and "page_variant" in plan["artifacts"], "Wrong page selection or output")
    manifest = ProducerManifest(supply / "manifest.json", plan["source"]["commit"], plan["plan_id"])
    require(manifest.file_sha == expected, "Wrong portable supply manifest")
    # Build B runs alongside the guest. Only the final gate and RC can join both.
    manifest.verify_selection(plan)
    if page_size == 65536:
        evidence = page_evidence(supply, plan)
        sdk_guest.producer(evidence, identity(supply / "sdk/build.json"), supply / "sdk/artifacts", {},
                           expected_commit=plan["source"]["commit"])
        for key, path in page_reports(page_size).items():
            if key not in ("sdk", "core", "io"):
                audit_probe(evidence, evidence.json(identity(supply / path)))
        manifest.verify_inputs([dict(row, path=Path(row["resolved_path"]).relative_to(supply).as_posix())
                                for row in evidence.index.values()])
    output.mkdir(parents=True)
    for name in page_files(page_size, manifest):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(supply / name, target)
    verify_page_supply(output, page_size, manifest)


def hosted_delta(supply, plan_path, expected, page_size=65536):
    """Bind the portable supply to the event, not just the uploaded plan."""
    import tempfile
    from foundation import ROOT
    from input_lock import exact_hash
    from verification_lineage import ProducerManifest

    exact_hash(expected)
    plan = read_json(plan_path)
    with tempfile.TemporaryDirectory() as directory:
        rebuilt = Path(directory) / "plan.json"
        subprocess.run([sys.executable, "-B", "scripts/verification_plan.py", "plan",
                        "--event-name", os.environ["GITHUB_EVENT_NAME"], "--event-json", os.environ["GITHUB_EVENT_PATH"],
                        "--ref", os.environ["GITHUB_REF"], "--report", rebuilt], cwd=ROOT, check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        profile = (plan["delivery_intent"], plan["verification_level"], plan["execution_mode"])
        require(plan == read_json(rebuilt) and "linux-arm64" in plan["targets"]
                and "page_variant" in plan["artifacts"] and plan.get("page_size") == page_size and (
                    profile == ("integration", "targeted", "consume") or
                    profile in (("qualification", "qualification", "consume"), ("release_candidate", "release", "assemble"))
                    and {"evidence_bundle", "offline_rebuild", "windows_trial"} <= set(plan["artifacts"])),
                "Wrong page variant event plan")
    manifest = ProducerManifest(supply / "manifest.json", plan["source"]["commit"], plan["plan_id"])
    require(manifest.file_sha == expected, "Wrong portable supply manifest")
    manifest.verify_selection(plan)
    verify_page_supply(supply, page_size, manifest)
    return plan, manifest


def build_delta_manifest(supply: Path, cache: Path, digest: str, *, plan=None, producer_manifest=None) -> dict:
    """Select only the original APEs needed to exercise 64 KiB boundaries."""
    import pages64k
    import sdk_guest
    from core_gate import Evidence, same, unique
    from foundation import ROOT
    from input_lock import check_portable_helper, consume_scoped_identity, exact_hash
    from startup import probe_arm_loader

    supply, cache = supply.resolve(), cache.resolve()
    from verification_plan import build_semantic_plan
    binding = {}
    if plan is None:
        require(producer_manifest is None, "A portable manifest requires an event plan")
        exact_hash(digest)
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification",
                                        run_context=os.environ))
    else:
        require(digest is None and producer_manifest, "Use the event plan and its producer manifest together")
        plan, portable = hosted_delta(supply, plan, producer_manifest)
        digest = plan["plan_id"]
        binding = dict(origin=plan["source"], producer_manifest=portable.file_sha, workloads=plan["workloads"],
                       target="linux-arm64", execution_mode="emulated-system",
                       scripts={name: identity(ROOT / "scripts" / name)["sha256"] for name in
                                ("qualification_guest.py", "arm64_guest.py", "verification_qualification.py")})
    evidence = page_evidence(supply, plan) if binding else Evidence({}, supply)
    producers = {name: identity(supply / path) for name, path in page_reports(65536).items()}
    distribution = supply / "sdk/artifacts"
    if binding:
        # The producer audited the full distribution. Rebind the entire member inventory
        # and all transported bytes to that same manifest before booting the selected images.
        product = evidence.report(producers["sdk"], "qaplet-sdk", ("build",))
        check_portable_helper(product["portable_helpers"], consume_scoped_identity(product, {}, False))
        portable.verify_inputs([dict(row, path="sdk/artifacts/" + row["file"]) for row in product["distribution"]])
    else:
        product = sdk_guest.producer(evidence, producers["sdk"], distribution, {})
    source = product["sdk_recipe"]["git_commit"]
    exact_hash(source, 40)
    require(product["sdk_recipe"]["working_tree_dirty"] is False and source == plan["source"]["commit"]
            and product["input_lock"]["sha256"] == plan["source"]["inputs"] and plan["plan_id"] == digest,
            "Page delta requires the exact clean source, lock and plan")
    ci = product["ci"]
    if ci is not None:
        require(ci["commit"] == source and all(re.fullmatch("[1-9][0-9]*", ci[k])
                for k in ("run_id", "run_attempt")), "Invalid SDK source or CI attempt")
    require(all((ci or {}).get(k) == plan["source"].get(key)
                for k, key in (("run_id", "run_id"), ("run_attempt", "attempt"))), "Wrong SDK run or attempt")
    components = unique(product["distribution"], "file")
    loader = distribution / "ape-aarch64.elf"
    files = [dict(checked_identity(distribution / name, components[name]), guest_path="/payload/" + name)
             for name in ("ape-aarch64.elf", "qaplet.com", "qaplet-host.com")]
    for folder, kind, name in (("pages64k", "pages64k-build", "pages64k"),
                               *((f"m2-probes/{key}", f"m2-{key}", f"m2-{key}") for key in PAGE_PROBES),
                               ("cli", "sdk-guest-cli-controller", "sdk-guest-cli")):
        row = evidence.report(producers[folder], kind, None if name == "pages64k" else ("build",))
        locked = consume_scoped_identity(row, {}, False)
        check_portable_helper(row["portable_helpers"], locked)
        require(row["ci"] == ci and same(row["portable_helpers"]["loader"], components[loader.name]),
                "Page probe has a different CI attempt or loader: " + name)
        artifact, = row["artifacts"]
        require(artifact["name"] == name and artifact["audit"]["status"] == "pass",
                "Expected one audited page probe: " + name)
        if not binding:
            audit_probe(evidence, row)
        if name == "pages64k":
            from workflow_support import parse_evidence_json
            refused, = row["negative_cases"]
            negative = refused["command"]
            require(negative in row["commands"] and negative["argv"][-2:] == [artifact["path"], "--suite"]
                    and refused["actual"]["case_id"] == "pages64k.environment" and refused["actual"]["status"] == "fail"
                    and parse_evidence_json(evidence.read(negative["stdout_log"])) == refused["actual"],
                    "Missing actual native wrong-environment rejection")
            if binding:
                evidence.command(negative, 1)
        path = supply / folder / "artifacts" / (name + ".com")
        files.append(dict(checked_identity(path, artifact), guest_path="/payload/" + path.name))
        if name == "pages64k":
            checked_identity(ROOT / "tests/native/pages64k.c", row["build"]["source"])
            page = {}
            pages64k.guest_manifest(argparse.Namespace(input_report=Path(producers[folder]["path"]),
                controlled_probe=False, artifact=path, loader=loader, guest_cache=cache), page)
            require(page["producer"] == producers[folder], "Changed pages64k producer")
            busybox = unique(page["files"], "guest_path")["/payload/busybox"]
            files.append(dict(identity(busybox["path"]), guest_path=busybox["guest_path"]))
        elif name.startswith("m2-"):
            require(row["source"]["git_commit"] == source and same(probe_arm_loader(row, 65536), components[loader.name]),
                    "Page probe SDK source or loader mismatch")
            checked_identity(ROOT / "tests/native" / (name.replace("-", "_") + ".c"), row["source"]["files"][0])
        else:
            require(row["build"]["flags"] == ["-Os", "-D_GNU_SOURCE"] and row["build"]["public_sdk_archive"] == "not linked"
                    and same(row["source"]["original"], row["source"]["retained"]), "Unexpected CLI controller inputs")
            checked_identity(ROOT / "tests/native/sdk_guest_cli.c", row["source"]["retained"])
    fixture = ROOT / "tests/fixtures/sdk/m2-guest-capture.sh"
    files.append(dict(identity(fixture), guest_path="/payload/" + fixture.name))
    # Startup and native I/O have independent producer reports. Keep every
    # image-specific measurement even when the rest of the suite runs natively.
    for folder, kind, names in (("core", "ape-build", ("hello", "quickjs-eval")),
                                ("io", "native-io", ("native-io",))):
        row = evidence.report(producers[folder], kind)
        require(row["ci"] == ci and same(row["portable_helpers"]["loader"], components[loader.name]),
                "Startup image CI or loader differs")
        artifacts = unique(row["artifacts"], "name")
        require(set(artifacts) == set(names), "Incomplete startup image set")
        for name in names:
            path = supply / folder / "artifacts" / (name + ".com")
            artifact = artifacts[name]
            require(artifact["audit"]["status"] == "pass", "Unaudited page image")
            files.append(dict(checked_identity(path, artifact), guest_path="/payload/" + path.name))
    if binding:
        selected = {Path(row["resolved_path"]).relative_to(supply).as_posix(): row for row in evidence.index.values()}
        for item in files:
            path = Path(item["path"])
            if path.is_relative_to(supply):
                selected[path.relative_to(supply).as_posix()] = item
        portable.verify_inputs([dict(row, path=name) for name, row in selected.items()])
    return {"schema_version": 1, "page_size": 65536, "sdk_development_plan_id": digest,
            "producers": producers, "source": source, "files": files, "commands": delta_commands(), **binding}


def execute_delta(supply, cache, output, plan_id, **options):
    from foundation import ROOT

    require(sys.platform == "linux" and platform.freedesktop_os_release()["ID"] == "ubuntu",
            "Full-system ARM64 guests require Ubuntu")
    supply, cache, output = (path.resolve() for path in (supply, cache, output))
    require(not any(output.is_relative_to(path) for path in (supply, cache)), "Guest output overlaps inputs")
    output.mkdir(parents=True)
    manifest = output / "manifest.json"
    write_json(manifest, build_delta_manifest(supply, cache, plan_id, **options), exclusive=True)
    run_guest(ROOT, cache, manifest, page_delta=True)
    return manifest, output / "guest.json"


def run_guest(root, cache, manifest, *, page_delta=False):
    lane = manifest.parent.name
    report = manifest.with_name("guest.json")
    watchdog = ["--timeout", "3600", "--long-lifecycle"] if lane == "single-lifecycle" else [
        "--timeout", "600" if lane == "mixed" else "700"]
    command_timeout = "60"
    if page_delta:
        from arm64_guest import SDK_DEVELOPMENT_COMMAND_TIMEOUT, SDK_DEVELOPMENT_TIMEOUT
        watchdog = ["--timeout", str(SDK_DEVELOPMENT_TIMEOUT)]
        command_timeout = str(SDK_DEVELOPMENT_COMMAND_TIMEOUT)
    selected = identity(manifest)
    commands = read_json(manifest)["commands"]
    require(commands, "Empty guest catalog for " + lane)
    run(root, "scripts/arm64_guest.py", "run", "--cache", cache, "--page-size", "65536",
        "--manifest", manifest, "--report", report, "--command-timeout", command_timeout, *watchdog)
    result = read_json(report)
    guest = result["guest"]
    require(result["report_kind"] == "arm64-guest" and result["status"] == "pass"
            and result["manifest"] == selected == identity(manifest) and result["report_id"]
            and (guest["os"], guest["architecture"], guest["execution_mode"], guest["page_size"],
                 guest["page_size_alias"], guest["smaps_kib"]) == ("Linux", "aarch64", "emulated-system", 65536, 65536, 64)
            and [(case["case_id"], case["status"]) for case in result["cases"]]
            == [(command["case_id"], "pass") for command in commands], "Incomplete ARM64 guest execution for " + lane)
    return result["report_id"], {"manifest": selected, "guest_report": identity(report)}


def selected_inputs(cache, support, oracle, npm_cache, output):
    differential = {"oracle_cache": str(oracle), "oracle_libraries": identity(support / "45-arm64-oracle-libraries.json"),
                    "oracle_library_cache": str(cache / "node-oracle-arm64-20261031"),
                    "guest_input_cache": str(cache / "inputs")}
    inputs = {**differential, "npm_cache": str(npm_cache), "npm_report": identity(output / "npm/materialized.json"),
              "python_cache": str(cache / "m3-python-arm64-20261031"),
              "python_report": identity(support / "45-arm64-python-v2.json")}
    return inputs, differential


def execute(root, staged, cache, support, output, *, timings=None, parallel=False):
    timings = {} if timings is None else timings
    require(sys.platform == "linux" and platform.freedesktop_os_release()["ID"] == "ubuntu",
            "Full-system ARM64 guests require Ubuntu")
    root, staged, cache, support, output = map(Path, (root, staged, cache, support, output))
    for directory in (root, staged, cache, support, output):
        require(directory.is_absolute() and directory.resolve() == directory, "Expected an absolute physical path")
    require(all(directory.is_dir() for directory in (root, staged, cache, support))
            and cache.parts[-2:] == (".cache", "guests"), "Missing frozen root, stage, .cache/guests or support")
    require(not any(output.is_relative_to(directory) for directory in (staged, cache, support)),
            "Guest output overlaps inputs")
    supply = staged / "m3-ubuntu-supply"
    acquisition = staged / "m3-oracle-inputs/out/m3-ci/oracle/acquisition.json"
    acquired = read_json(acquisition)
    npm = read_json(staged / "m3-npm-inputs/out/m3-ci/npm/acquisition.json")
    source = check_supply(supply, acquired, npm)
    python_report = support / "45-arm64-python-v2.json"
    libraries = support / "45-arm64-oracle-libraries.json"
    runtime = read_json(python_report)
    output.mkdir(parents=True, exist_ok=False)
    oracle = oracle_inputs(root, staged, output, acquired)
    paths = output / "paths.json"
    write_json(paths, path_mappings(cache, support, oracle, acquired, runtime, read_json(libraries)), exclusive=True)
    npm_cache = staged / "m3-npm-inputs/.cache/npm-m3-02"
    npm_report = output / "npm/materialized.json"
    with timed(timings, "npm"):
        run(root, "scripts/npm_inputs.py", "materialize", "--cache", npm_cache,
            "--output", output / "npm/materialized", "--report", npm_report)
    materialized = read_json(npm_report)
    require(materialized["status"] == "pass" and materialized["source_commit"] == source
            and all(materialized[key] == npm[key] for key in ("packages", "graph")),
            "Offline npm materialization differs from the selected source or acquisition")
    inputs, differential = selected_inputs(cache, support, oracle, npm_cache, output)
    manifests = {}
    for lane, arguments in exports(supply, oracle, acquisition, inputs, paths):
        manifest = output / lane / "manifest.json"
        with timed(timings, "export/" + lane):
            run(root, *arguments, "--output", manifest.with_name("export.json") if lane in PLATFORM else manifest)
            if lane in PLATFORM:
                platform_manifest(manifest, runtime["bundle"], inputs, supply)
        manifests[lane] = manifest

    def launch(name):
        with timed(timings, "run/" + name):
            return run_guest(root, cache, manifests[name])

    if parallel:
        # One short boot populates the shared kernel cache. Each later boot
        # owns its initramfs, journal and output directory, including endurance.
        completed = {"mixed-c": launch("mixed-c")}
        remaining = [name for name in manifests if name not in completed]
        with ThreadPoolExecutor(max_workers=2) as pool:
            completed.update(zip(remaining, pool.map(launch, remaining), strict=True))
    else:
        completed = {name: launch(name) for name in manifests}
    require(len({key for key, _ in completed.values()}) == len(manifests), "Duplicate guest report ID")
    results = {name: result for name, (_, result) in completed.items()}

    def lanes(names):
        return {"lanes": {name: results[name] for name in names}}

    actual, cases = output / "actual64.json", output / "cases64.json"
    write_json(actual, {"schema_version": 1, **lanes(ENDURANCE)}, exclusive=True)
    write_json(cases, {"schema_version": 1, "public": lanes(PUBLIC),
                       "platform": {**lanes(PLATFORM), "inputs": inputs},
                       "differential": {**lanes(DIFFERENTIAL), "inputs": differential}}, exclusive=True)
    return actual, cases


def main():
    parser = argparse.ArgumentParser(description="Run offline ARM64 64 KiB guests on Ubuntu")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--page-delta", action="store_true", help="Run the single-boot page-size check")
    mode.add_argument("--page-supply", action="store_true", help="Stage only the selected page inputs")
    mode.add_argument("--verify-page-supply", action="store_true")
    parser.add_argument("--page-size", type=int, choices=(4096, 65536))
    for name in ("root", "staged", "cache", "support", "output", "supply"):
        parser.add_argument("--" + name, type=Path)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--plan-id")
    choice.add_argument("--plan", type=Path)
    parser.add_argument("--producer-manifest")
    args = parser.parse_args()
    deep = (args.root, args.staged, args.support)
    if args.page_supply or args.verify_page_supply:
        if (not all((args.supply, args.plan, args.producer_manifest, args.page_size))
                or bool(args.output) != args.page_supply or any((*deep, args.cache, args.plan_id))):
            parser.error("Page supply needs --supply, --plan, --producer-manifest, --page-size and staging --output")
        if args.page_supply:
            stage_page_supply(args.supply, args.output, read_json(args.plan), args.page_size, args.producer_manifest)
        else:
            hosted_delta(args.supply, args.plan, args.producer_manifest, args.page_size)
        return
    if not args.output or not args.cache or args.page_size:
        parser.error("Guest execution requires --output and --cache and uses its fixed page size")
    if args.page_delta:
        if any(deep) or not args.supply or not (args.plan or args.plan_id) or bool(args.plan) != bool(args.producer_manifest):
            parser.error("--page-delta requires --supply and either --plan-id or --plan with --producer-manifest")
    elif args.supply or args.plan_id or args.plan or args.producer_manifest or not all(deep):
        parser.error("deep guest execution requires --root, --staged and --support")
    try:
        paths = (execute_delta(args.supply, args.cache, args.output, args.plan_id,
                               plan=args.plan, producer_manifest=args.producer_manifest) if args.page_delta
                 else execute(args.root, args.staged, args.cache, args.support, args.output))
        for path in paths:
            print(path)
    except (BuildError, OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"ARM64 guest execution failed: {error}\n")


if __name__ == "__main__":
    main()
