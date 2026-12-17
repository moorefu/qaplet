# SPDX-License-Identifier: MIT
"""Replay the M3-hosted legacy SDK and C9 originals from authenticated native stages."""

from collections import Counter
import json
from pathlib import PurePosixPath, PureWindowsPath
import re

from core_gate import Evidence, interval, normalized, require, same, unique
from m2_native_matrix import validate_cycle, validate_examples
from m3_ci import (CYCLE_ARTIFACT, CYCLE_BUILD, CYCLE_TARGETS, CYCLE_TIMEOUT, PRODUCER,
                   DARWIN_CYCLE_TARGETS, read_cycle_original, verify_cycle_console, verify_cycle_supply)
from m3_native_matrix import CI_SUPPLY, TARGETS, validate_loader
import sdk
import sdk_legacy
import sdk_m2_example
from sdk_matrix import original_path, validate_mixed_child, validate_timeout
from workflow_support import identity


SUPPLY = "out/m3-ci/supply"
RESULTS = "out/m3-ci/results"
MODES = (("lifecycle", 1000), ("mixed", 100))
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


class ContinuityEvidence(Evidence):
    """Use the authenticated archive and exact Git mounts with the older readers."""

    def __init__(self, originals):
        super().__init__({}, originals.product_checkout)
        self.originals = originals

    def resolve(self, value):
        return self.originals.path(value)

    def reference(self, path):
        return {**identity(self.resolve(path)), "path": path}

    def bound(self, path, record):
        require(isinstance(record, dict) and normalized(record["path"]) == normalized(path)
                and type(record["size_bytes"]) is int and re.fullmatch(r"[0-9a-f]{64}", record["sha256"]),
                "Unbound original: " + path)
        return record


def lane_at(evidence, prefix, target, scope, provider, handoff):
    path = f"{prefix}/{RESULTS}/{scope}/lane.json"
    ref = evidence.reference(path)
    lane = evidence.json(ref)
    require((lane["schema"], lane["scope"], lane["target"], lane["status"])
            == ("qaplet-m3-ci-lane.v1", scope, target, "pass") and lane["formal_m3"] is False,
            "Contradictory native lane: " + scope)
    ci = lane["ci"]
    require((ci["commit"], ci["run_id"], ci["run_attempt"])
            == (provider["source_commit"], str(provider["run_id"]), str(provider["attempt"])),
            "Native " + scope + " lane came from another provider run or attempt")
    lineage = evidence.bound(f"{prefix}/{SUPPLY}/lineage.json", lane["lineage"])
    require(evidence.json(lineage) == handoff and handoff["schema"] == CI_SUPPLY and handoff["status"] == "pass"
            and lane["source"] == provider["source_commit"]
            and all(lane[key] == handoff[key] for key in ("source", "recipe", "sdk")),
            "Native " + scope + " lane differs from the selected Ubuntu lineage")
    host = lane["host"]
    system, arch = TARGETS[target]
    require((host["os"], host["cpu"], host["execution_arch"], host["execution_mode"]) == (system, arch, arch, "native")
            and type(host["page_size"]) is int and host["page_size"] > 0 and host["kernel"],
            "Native " + scope + " lane has incorrect measured host")
    return ref, lane


def launch_at(evidence, prefix, target, lane, child, handoff, *, legacy):
    loader = lane["loader"]
    manifest = child.get("loader_manifest")
    if target == "win-x64":
        require(child["loader"] == loader == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Native Windows lane requires its direct PE route")
        validate_loader(evidence.originals, target, lane["host"], handoff, None, manifest)
        return []
    system, arch = TARGETS[target]
    filename = f"ape-{arch}." + ("macho" if system == "Darwin" else "elf")
    official_arm = target == "linux-arm64" and lane["host"]["page_size"] != 65536
    loader_dir = "official-arm64" if official_arm else "loaders"
    evidence.bound(f"{prefix}/{SUPPLY}/{loader_dir}/{filename}", loader)
    keys = ("path", "sha256", "size_bytes", "os", "arch")
    require(all(child["loader"][key] == loader[key] for key in keys)
            and (loader["os"], loader["arch"]) == (system, arch)
            and (not legacy or child["loader"]["sha256_after"] == loader["sha256"]),
            "Native child loader differs from its selected lane")
    require((manifest is None) == official_arm, "Native child loader manifest route differs")
    if manifest is not None:
        evidence.bound(f"{prefix}/{SUPPLY}/loaders/helpers.json", manifest)
        require(same(manifest, handoff["loaders"]), "Native loader manifest differs from its supply")
    validate_loader(evidence.originals, target, lane["host"], handoff, loader, manifest)
    return [loader["path"]]


def command_interval(report, command, timeout):
    start, end = interval(command)
    start_report, end_report = interval(report)
    require(start_report <= start <= end <= end_report
            and type(timeout) in (int, float) and 0 < timeout <= 3600
            and (end - start).total_seconds() <= timeout
            and type(command["exit_code"]) is int and command["timed_out"] is False,
            "Native command interval, exit or deadline differs")
    return (end - start).total_seconds()


def raw_command(evidence, command, directory, leaf):
    streams = []
    for stream in ("stdout", "stderr"):
        path = command[f"{stream}_log"]
        require(normalized(path) == f"{directory}/{leaf}.{stream}.log",
                "Native command raw log path differs: " + leaf)
        streams.append(evidence.read(path))
    return streams


def verify_darwin_probes(evidence, host, commands, prefix, path, target):
    keys = ("sysctl.proc_translated", "hw.optional.arm64")
    expected = ({"exit_code": 0, "stdout": "0\n", "stderr": ""},
                {"exit_code": 0, "stdout": "1\n", "stderr": ""}) if target == "darwin-arm64" else (
        {"exit_code": 1, "stdout": "", "stderr": f"sysctl: unknown oid '{keys[0]}'\n"},
        {"exit_code": 1, "stdout": "", "stderr": f"sysctl: unknown oid '{keys[1]}'\n"},
    )
    require(host["translation"] == dict(zip(keys, expected)), "Darwin native architecture observations differ")
    require(len(commands) == 2, "Missing Darwin native host probe")
    for key, outcome, command in zip(keys, expected, commands):
        require(command["argv"] == ["/usr/sbin/sysctl", "-n", key] and command["cwd"] == prefix
                and command["timed_out"] is False and type(command["exit_code"]) is int
                and command["exit_code"] == outcome["exit_code"], "Darwin native host probe differs")
        require(raw_command(evidence, command, path, key) == [outcome[name].encode() for name in ("stdout", "stderr")],
                "Darwin native host probe output differs")


def verify_darwin_host(evidence, lane, incoming, prefix, directory, target, *, raw=None):
    if not target.startswith("darwin-"):
        require(lane["commands"] == [], "Unexpected host probe for non-Darwin native lane")
        return []
    if raw is None:
        raw = normalized(incoming["evidence_directory"])
    probes = incoming["commands"][:2]
    for commands, path in ((lane["commands"], directory), (probes, raw)):
        verify_darwin_probes(evidence, lane["host"], commands, prefix, path, target)
    return probes


def verify_consumer(evidence, legacy, prefix, raw, result, launch, invocation):
    contract = legacy["consumer_identity"]["contract"]
    inventory = unique(contract["files"], "file")
    ordered = sdk.consumer_contract()
    fields = ("version", "host_cases", "cli_cases", "example_cases", "m2_example_cases")
    require(set(contract) == set(ordered) and inventory.keys() == {row["file"] for row in ordered["files"]}
            and all(contract[key] == ordered[key] for key in fields)
            and contract["sha256"] == sdk.digest({key: value for key, value in contract.items() if key != "sha256"}),
            "Legacy consumer catalog differs from the supported public SDK contract")
    inputs = unique(legacy["consumer_identity"]["inputs"], "file")
    require(inputs.keys() == inventory.keys(), "Complete retained legacy consumer inputs required")
    for name, record in inputs.items():
        source = f"{prefix}/{name}"
        retained = f"{raw}/consumer-inputs/{name}"
        require(same(record["original"], inventory[name]) and same(record["retained"], inventory[name]),
                "Legacy consumer input digest differs: " + name)
        evidence.read(evidence.bound(source, record["original"]))
        evidence.read(evidence.bound(retained, record["retained"]))

    context = legacy["consumer_identity"]["invocation"]
    entry = context["entrypoint"]
    entrypoint = f"{prefix}/scripts/sdk_legacy.py"
    evidence.read(evidence.bound(entrypoint, entry["original"]))
    evidence.read(evidence.bound(f"{raw}/consumer-entrypoint.py", entry["retained"]))
    host = legacy["host"]
    loader_dir = normalized(launch[0]).rsplit("/", 1)[0] if launch else f"{prefix}/{SUPPLY}/loaders"
    argv = [entrypoint, "run", "--expected-os", host["os"], "--expected-arch", host["execution_arch"],
            "--runner-label", host["runner_label"], "--loader-dir", loader_dir,
            "--build-report", f"{prefix}/{SUPPLY}/{PRODUCER}",
            "--artifact", f"{prefix}/{SUPPLY}/sdk/artifacts/qaplet-host.com", "--report", normalized(result["path"])]
    require(type(invocation["exit_code"]) is int and invocation["exit_code"] == 0
            and list(map(normalized, invocation["argv"][1:])) == argv
            and context["argv"] == invocation["argv"][1:] and normalized(context["cwd"]) == prefix
            and same(entry["original"], entry["retained"]), "Legacy consumer command or entrypoint differs")


def verify_sdk_case(evidence, legacy, producer, case, item, artifacts, raw, launch, prefix):
    case_id, name, arguments, code, output, error, contains = item
    command, = case["commands"]
    host = legacy["host"]
    optional = not sdk_legacy.required(case_id, host["os"])
    require(case["required"] is (not optional) and same(case["artifact"], artifacts[name]) and
            normalized(case["artifact"]["path"]) == normalized(artifacts[name]["path"])
            and case["sdk_sha256"] == producer["sdk"]["sha256"]
            and interval(case) == interval(command), "Legacy case/APE/command identity differs: " + case_id)
    validate_timeout(case_id, case, command, host)
    elapsed = command_interval(legacy, command, command["timeout_seconds"])
    immediate = case_id in ("qaplet.eval-unsettled", "qaplet.run-unsettled")
    require(not immediate or elapsed < 2, "Legacy unsettled CLI entry did not fail immediately")
    mixed = case_id in sdk_legacy.MIXED_CASES
    example = name == "qaplet-m2-example"
    work = f"{raw}/{case_id}"
    suffix = case_id.split(".", 1)[1]
    input_path = work + ("/missing.bin" if suffix == "file-error" else "/input.bin")
    artifact = normalized(artifacts[name]["path"])
    artifact_dir = artifact.rsplit("/", 1)[0]
    tokens = {"{modules}": artifact_dir + "/sdk/modules", "{cli}": normalized(artifacts["qaplet"]["path"]),
              "{self}": artifact, "{launcher}": normalized(launch[0]) if launch else "-",
              "{child}": artifact_dir + "/sdk/process-child.exe", "{input}": input_path}
    expected_argv, actual_argv = [*map(normalized, launch), artifact], list(command["argv"])
    for offset in range(len(expected_argv)):
        actual_argv[offset] = original_path(actual_argv[offset], command["cwd"])
    for i, argument in enumerate(arguments, len(expected_argv)):
        for token, value in tokens.items():
            if token in argument:
                argument = argument.replace(token, value)
                actual_argv[i] = normalized(actual_argv[i])
        expected_argv.append(argument)
    require(actual_argv == expected_argv and normalized(command["cwd"]) == (work if mixed or example else prefix),
            "Legacy case invocation contradicts the fixed catalog: " + case_id)

    stdout, stderr = raw_command(evidence, command, raw, case_id)
    actual = case["actual"]
    require(stdout == actual["stdout"].encode() and stderr == actual["stderr"].encode()
            and type(actual["exit_code"]) is int and actual["exit_code"] == command["exit_code"]
            and actual["timed_out"] is False, "Legacy actual output or exit differs from raw logs: " + case_id)
    expected = {"exit_code": code, "stdout": output, "stderr_contains" if contains else "stderr": error}
    if name == "qaplet":
        expected["maximum_elapsed_seconds"] = 2 if immediate else None
    if example:
        expected = sdk_m2_example.expected(suffix)
        if suffix in ("normal", "cancel", "cleanup-pending"):
            require(evidence.read(evidence.bound(input_path, case["input"])) == sdk_m2_example.FILE_BYTES,
                    "Legacy M2 example input differs")
        else:
            require(case["input"] is None, "Unexpected legacy M2 example file input")
    require(case["expected"] == expected, "Legacy case declares different expected behavior: " + case_id)
    if optional and case["status"] == "blocked":
        require(command["exit_code"] in (77, 77 << 8) and not stdout
                and re.fullmatch(rb"file-symlink fixture unavailable: errno=[0-9]+\r?\n", stderr) is not None,
                "Optional legacy case lacks actual symlink permission refusal")
    else:
        require(case["status"] == "pass", "Required legacy case did not pass: " + case_id)
        if not example:
            require(command["exit_code"] == code and stdout == output.encode() and
                    (error.encode() in stderr if contains and error else stderr == error.encode()),
                    "Legacy case raw output violates its public contract: " + case_id)
    if mixed:
        validate_mixed_child(case, producer, artifact, work, evidence)
        evidence.read(case["process_child"]["original"])
        marker = evidence.bound(f"{work}/mixed-result.txt", case["marker"])
        trace = evidence.bound(f"{work}/mixed-waits.ndjson", case["wait_trace"])
        waits = [json.loads(line) for line in evidence.read(trace).splitlines()]
        require(evidence.read(marker) == stdout and waits == case["wait_observations"]
                and [event["requested_active_wait_ms"] for event in waits] == [0, 5, 5]
                and case["native_cleanup_complete"] is (case_id != "qaplet-host.m2-mixed-nonreturning"),
                "Legacy mixed wait trace or physical cleanup differs: " + case_id)
    return command


def verify_legacy(evidence, prefix, target, lane, handoff, producer):
    directory = f"{prefix}/{RESULTS}/legacy"
    result = evidence.bound(directory + "/legacy.json", lane["result"])
    legacy = evidence.report(result, "qaplet-sdk-legacy", {"run"})
    require(legacy["ci"] == lane["ci"] and legacy["host"] == lane["host"] and legacy["release_ready"] is False,
            "Legacy SDK execution does not match its authenticated native lane")
    producer_ref = evidence.bound(f"{prefix}/{SUPPLY}/{PRODUCER}", legacy["producer_report"])
    require(same(producer_ref, handoff["supplier"]) and evidence.json(producer_ref) == producer
            and all(legacy[key] == producer[key] for key in
                    ("input_lock", "source", "toolchain", "build", "sdk", "sdk_recipe", "package", "distribution")),
            "Legacy SDK producer identity or supplied component differs")
    launch = launch_at(evidence, prefix, target, lane, legacy, handoff, legacy=True)
    raw = f"{directory}/evidence/{legacy['report_id']}"
    require(UUID.fullmatch(legacy["report_id"]) and normalized(legacy["evidence_directory"]) == raw,
            "Legacy SDK raw evidence directory differs from its report")
    invocation, = lane["invocations"]
    require(type(lane["exit_code"]) is int and lane["exit_code"] == 0, "Legacy SDK lane failed")
    verify_consumer(evidence, legacy, prefix, raw, result, launch, invocation)

    supplied, artifacts = unique(producer["artifacts"], "name"), unique(legacy["artifacts"], "name")
    require(artifacts.keys() == supplied.keys(), "Complete legacy SDK artifact inventory required")
    for name, artifact in artifacts.items():
        evidence.bound(f"{prefix}/{SUPPLY}/sdk/artifacts/{name}.com", artifact)
        require(same(artifact, supplied[name]) and artifact["sha256_after"] == artifact["sha256"]
                and artifact["audit"]["status"] == "pass", "Legacy SDK APE differs from its sealed supply: " + name)
        evidence.originals.file(artifact)
    catalog = sdk_legacy.select_cases(legacy["host"])
    expected_selection = sdk_legacy.selection(catalog, legacy["host"]["os"])
    cases = unique(legacy["cases"])
    require(len(cases) == 229 and legacy["case_ids_sha256"] == sdk_legacy.LEGACY_IDS_SHA256
            and legacy["case_selection"] == expected_selection
            and [{"case_id": case["case_id"], "required": case["required"]} for case in cases.values()] == expected_selection
            and legacy["required_cases"] == [row["case_id"] for row in expected_selection if row["required"]],
            "Complete authoritative 229-case legacy selection required")
    commands = verify_darwin_host(evidence, lane, legacy, prefix, directory, target)
    for item in catalog:
        commands.append(verify_sdk_case(evidence, legacy, producer, cases[item[0]], item, artifacts, raw, launch, prefix))
    examples = validate_examples(legacy, evidence)
    unavailable = [case_id for case_id, item in cases.items() if item["status"] == "blocked"]
    require(legacy["commands"] == commands and legacy["unavailable_cases"] == unavailable
            and legacy["lifecycle"] == {"case_id": "qaplet-host.lifetime", "minimum_cycles": 1000,
                                        "completed_cycles": 1000, "status": "pass"},
            "Legacy SDK commands, optional gaps or lifetime contradict the replay")
    return {"status": "pass", "result": result, "counts": dict(Counter(row["status"] for row in cases.values())),
            "public_examples": examples, "optional_unavailable": unavailable}


def verify_c9_run(evidence, prefix, target, lane, handoff, producer, mode, count, invoked, product_checkout):
    directory = f"{prefix}/{RESULTS}/{lane['scope']}"
    row = lane["cycles"][mode]
    ref = evidence.bound(f"{directory}/{mode}.json", row["result"])
    child = evidence.report(ref, "qaplet-m2-cycles", {"run"})
    require(row["status"] == "pass" and type(row["requested"]) is int and row["requested"] == count
            and type(row["exit_code"]) is int and row["exit_code"] == 0
            and type(invoked["exit_code"]) is int and invoked["exit_code"] == 0
            and child["ci"] is None and child["controlled_probe"] is False and child["host"] == lane["host"]
            and child["producer_report"] == lane["producer"] and child["fixture_producer"] == lane["fixture"]
            and child["sdk"] == producer["sdk"] and child["sdk_recipe"] == producer["sdk_recipe"],
            "Historical C9 child host, execution or SDK producer differs")
    launch = launch_at(evidence, prefix, target, lane, child, handoff, legacy=False)
    loader_dir = normalized(launch[0]).rsplit("/", 1)[0] if launch else f"{prefix}/{SUPPLY}/loaders"
    host = child["host"]
    script = f"{prefix}/scripts/sdk_m2_cycles.py"
    argv = [script, "run", "--producer", normalized(lane["producer"]["path"]), "--supplied", f"{prefix}/{SUPPLY}/sdk/artifacts",
            "--fixture-producer", normalized(lane["fixture"]["path"]), "--artifact", normalized(lane["artifact"]["path"]),
            "--mode", mode, "--requested", str(count), "--loader-dir", loader_dir, "--expected-os", host["os"],
            "--expected-arch", host["execution_arch"], "--runner-label", host["runner_label"],
            "--timeout", str(CYCLE_TIMEOUT), "--report", f"{directory}/{mode}.json"]
    require(list(map(normalized, invoked["argv"][1:])) == argv, "Historical C9 outer command differs")

    case, = child["cases"]
    command = case["command"]
    windows = target == "win-x64"
    path_type = PureWindowsPath if windows else PurePosixPath
    require(UUID.fullmatch(child["report_id"]), "Invalid C9 raw evidence directory ID")
    raw = path_type(directory) / "evidence" / child["report_id"]
    work = raw / mode
    executable = lane["artifact"]["path"]
    expected = [*launch, executable, "--" + mode, str(count)]
    if mode == "mixed":
        expected += [executable, launch[0] if launch else "-", str(work / "input.bin")]
    probes = verify_darwin_host(evidence, lane, child, prefix, directory, target, raw=normalized(str(raw)))
    require(case["status"] == "pass" and case["required"] is True and case["artifact"] == lane["artifact"]
            and child["commands"] == [*probes, command] and command["exit_code"] == 0, "Historical C9 execution did not pass")
    command_interval(child, command, command["timeout_seconds"])
    progress_ref = case["progress"]
    progress = read_cycle_original(evidence, progress_ref, work / "cycles-progress.ndjson")
    if windows and mode == "mixed":
        verify_cycle_console(child, command, raw, work, expected, progress, evidence, supervisor_prefix=invoked["argv"][:2])
    else:
        require(command["argv"] == expected and command["cwd"] == str(work) and command["timeout_seconds"] == CYCLE_TIMEOUT,
                "Historical C9 direct native command differs")
        stdout, stderr = raw_command(evidence, command, normalized(str(raw)), mode)
        require(stdout == progress and not stderr, "Historical C9 stdout differs from authoritative progress")
        if mode == "mixed":
            require(evidence.read(str(work / "input.bin")) == b"I\0\xffN\n", "Historical C9 mixed input differs")
    observations = validate_cycle(child, producer, evidence, mode, count, product_checkout=product_checkout)
    require(observations == row["observations"] and type(observations["requested"]) is int
            and observations["requested"] == observations["completed"] == count
            and type(observations["fixture_protocol_version"]) is int and observations["fixture_protocol_version"] == 9
            and observations["native_cleanup_complete"] is True, "Historical C9 final observations contradict raw replay")
    return {"status": "pass", "result": ref, "progress": progress_ref, "observations": observations}


def cycle_scope(target, checkout):
    if target in CYCLE_TARGETS:
        return "m2-c9"
    # The original C workflow never ran C9 on Darwin. Select the supplement
    # from the authenticated product checkout, never from the submitted lanes.
    if target in DARWIN_CYCLE_TARGETS:
        from release_alpha import TARGET
        from workflow_support import parse_evidence_json
        matrix = parse_evidence_json((checkout / "compat/matrix.json").read_bytes())
        if matrix["identity"]["version"] == TARGET:
            return "m2-darwin-c9"
    return None


def verify_target(originals, prefix, target, provider, handoff):
    """Replay one authenticated provider stage and the same run's Ubuntu supply."""
    evidence = ContinuityEvidence(originals)
    legacy_ref, legacy = lane_at(evidence, prefix, target, "legacy", provider, handoff)
    original_supply = f"{handoff['workspace']}/{SUPPLY}"
    producer_ref = evidence.bound(f"{original_supply}/{PRODUCER}", handoff["supplier"])
    producer = evidence.json(producer_ref)
    ci = producer["ci"]
    require((ci["commit"], ci["run_id"], ci["run_attempt"]) ==
            (provider["source_commit"], str(provider["run_id"]), str(provider["attempt"]))
            and producer["sdk_recipe"]["git_commit"] == handoff["source"]
            and producer["sdk_recipe"]["sha256"] == handoff["recipe"] == producer["sdk"]["recipe_id"]
            and producer["sdk"]["sha256"] == handoff["sdk"], "Legacy Ubuntu producer differs from its provider lineage")
    report = {"status": "pass", "target": target, "producer": producer_ref, "lineage": legacy["lineage"],
              "legacy_sdk": {"lane": legacy_ref, **verify_legacy(evidence, prefix, target, legacy, handoff, producer)}}
    scope = cycle_scope(target, originals.product_checkout)
    if scope:
        c9_ref, lane = lane_at(evidence, prefix, target, scope, provider, handoff)
        require(lane["host"] == legacy["host"] and lane["ci"] == legacy["ci"], "Historical C9 runner differs from legacy SDK")
        require(set(lane["cycles"]) == {mode for mode, _ in MODES} and len(lane["invocations"]) == len(MODES),
                "Complete historical C9 lifecycle and mixed originals required")
        supplied, _, fixture, artifact = verify_cycle_supply(
            originals.path(original_supply), handoff, evidence, product_checkout=originals.product_checkout,
            original_supply=PurePosixPath(original_supply),
        )
        for key, expected, identity_record in (("producer", PRODUCER, supplied), ("fixture", CYCLE_BUILD, fixture),
                                               ("artifact", CYCLE_ARTIFACT, artifact)):
            reference = evidence.bound(f"{prefix}/{SUPPLY}/{expected}", lane[key])
            require(same(reference, identity_record), "Historical C9 lane supply differs: " + key)
        report["historical_c9"] = {"status": "pass", "lane": c9_ref, "fixture": fixture, "artifact": artifact,
                                   "cycles": {mode: verify_c9_run(evidence, prefix, target, lane, handoff, producer,
                                                                  mode, count, invoked, originals.product_checkout)
                                              for (mode, count), invoked in zip(MODES, lane["invocations"])}}
    report["verified_raw_references"] = len(evidence.index)
    return report
