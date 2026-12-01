#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run and replay sealed public C exit and finish contracts on native targets."""
from dataclasses import dataclass
from functools import partial
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

import m3_checkpoint_c as public_c
from m3_checkpoint_c import (ARTIFACTS, HOST_MEASUREMENT, ORDINARY, TIMEOUT, fingerprint, host_logs,
                             native_launcher, record_path, require, selected_file, verify_interval,
                             verify_receipt_lineage)
from m3_format_c import OUTPUT_LIMIT, STREAMS, compile_consumer
from m3_package_c import checked_file, fixture_graph
from node_buffer_acceptance import node_environment
from node_oracle import supervised
from sdk import digest
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
SCOPE = "exit-finish-c"
EXIT_HOST, ALLOCATION_HOST, FINISH_HOST = "qaplet-node-exit", "qaplet-node-exit-allocation", "qaplet-node-finish"
SPEC = public_c.PackageBuild(
    SCOPE, "sdk/node-exit", (),
    {EXIT_HOST: ("host-node-exit.c", "sdk_node_exit.c", ()),
     ALLOCATION_HOST: ("host-node-exit.c", "sdk_node_exit.c", ("malloc",)),
     FINISH_HOST: ("host-node-finish.c", "sdk_node_finish.c", ())},
    "node_exit_finish_consumers", {ALLOCATION_HOST: ("-DQAPLET_EXIT_ALLOCATOR_PROBE",)},
)
DRIVERS = ("scripts/sdk_node_exit.py", "scripts/sdk_node_finish.py")
REVIEWED_HOSTS = {
    "sdk_node_exit.c": "d806cbf737f55233189deda6187f55704b1bea23d721fb19919b6c2d1bc5a279",
    "sdk_node_finish.c": "99e72789f5d7991ebc2a5fbd886b6f20a91c7f09d9df7b5a28b8db8810d75e52",
}
STORAGE_FIELD = "engine_bytes_after_drive_minus_pre_exit"
CALLBACKS = ("event", "warning", "timer", "abort", "tick", "microtask")

STRONG_MODES = ("sync", "signed", "async", "executor", "then", "await", "async-generator", "generator-await",
                "esm", "tla", "dynamic", *CALLBACKS, "pending-tick", "pending-microtask")
RESOURCE_MODES = {
    "held": public_c.HELD,
    "stop": ORDINARY,
    "stop-thread": "controlled-external-stop",
    "heap": "controlled-engine-quota",
    "allocation": public_c.ALLOCATION,
    "close": ORDINARY,
}
STRONG = tuple("exit-" + mode for mode in STRONG_MODES)
RESOURCES = tuple("exit-" + mode for mode in RESOURCE_MODES)
FINISH = {"20-c-held": ("finish-held",), "20-c-unsettled-throw": ("finish-unsettled-throw",)}
CONTRACTS = {"19-exit-resources": RESOURCES, **FINISH}


@dataclass(frozen=True)
class Case:
    host: str
    mode: str
    kind: str

    def arguments(self, cwd):
        return [self.mode] if self.host == FINISH_HOST else [self.mode, str(cwd / "fixture")]


CASES = {
    **{name: Case(EXIT_HOST, mode, ORDINARY) for name, mode in zip(STRONG, STRONG_MODES, strict=True)},
    **{name: Case(ALLOCATION_HOST if mode == "allocation" else EXIT_HOST, mode, kind)
       for name, (mode, kind) in zip(RESOURCES, RESOURCE_MODES.items(), strict=True)},
    "finish-held": Case(FINISH_HOST, "held", public_c.HELD),
    "finish-unsettled-throw": Case(FINISH_HOST, "unsettled-throw", ORDINARY),
}

# Final file paths, lengths and SHA-256 values from the reviewed sources.
FIXTURE_DIGESTS = {
    "exit-sync": "3282746505037cc17e2b0eea7003da7881dd48baf78fcd1c1e335cf0eb60beaa",
    "exit-signed": "fbc9229ebe5d1cb148d6ddd89f886fb5313818f1ef54d3aeaff758c09455e797",
    "exit-async": "217d186336cf9e277d36578a72f5526b91b15ebb7bef96183aa679436ccf38e8",
    "exit-executor": "e91564eba135057fd313416d58f7acf373b15addae95e0611a419e5725d67bea",
    "exit-then": "fd6248898670fc6c98c779df26720a84e4e7fc7ab9e1929c248d473644e3d2b6",
    "exit-await": "bc55f1b3f08d781fc7c925055e134dd63f2ea1ef850ec55153ce4309fcbbcc46",
    "exit-async-generator": "fcb7d2740cf50edffbd56b30906805dc8280ee81976b48398ab44c3a05a0afb6",
    "exit-generator-await": "023b146224e38e3e3551cbb550606aecd4411d7e2291ce60e5ce637cddc2b036",
    "exit-esm": "6e1691c5f3898501c5cb3bb27c829def64a461b9e69c6e9975a44977467256fd",
    "exit-tla": "8b80075373d8fc3adcac5cdef9da23e87c0ea1f96961ba092e75e86585fe5c76",
    "exit-dynamic": "108729cdd43bb3d4dd53b00b7836ac51caeacbdb36e23a9159f4773359cbf23c",
    "exit-event": "bd22044ac5a20ac3a913e5ed98d0219663b044d81f60ea24fe5bea1074147975",
    "exit-warning": "e47b6ebd9979179090ca67ecdc0a69fc48a03601df784fb412b0a7934f0b746b",
    "exit-timer": "c7ca1ba11ba66eeba23fc98ce645f99b3c5f72496049661432341f15306d8363",
    "exit-abort": "8d9a2cd44f1d8b5426e4aa803e59c4343346b4bb84e0c39a86de1b4b0d667877",
    "exit-tick": "ac89d97d83bb2b12f03f0cd7bae526758e270ee44d7714e6cf8c02fdc4422162",
    "exit-microtask": "f66a7bbd0f324bf1b9f4514a8c84dd44de30f783933c28ddb2352e18afd8832e",
    "exit-pending-tick": "ec6417651e90361203a041ba6348734c2d8239928e6a98be370b045ee87789c5",
    "exit-pending-microtask": "e546bdd5bff844be3cd41836edcb0b9f34baaab4565a3d2349d676996b5389b7",
    "exit-held": "217d186336cf9e277d36578a72f5526b91b15ebb7bef96183aa679436ccf38e8",
    "exit-stop": "02b88f18241a1d117675abeb28c1358d7e1add2f8ac35ab250b1f85438fbab4a",
    "exit-stop-thread": "02b88f18241a1d117675abeb28c1358d7e1add2f8ac35ab250b1f85438fbab4a",
    "exit-heap": "45f15cda650610577f1419d3c29c95ec4189d1ed0612065eaaa67628aae4339a",
    "exit-allocation": "37a6f73c1c15f13feea09db9a6a7f14b44b31c029896bcf337cb3ca2b1b7ace9",
    "exit-close": "b0db9f90088b563322048492381de87e46d8e5b0d77997e2d873a3d5eed7eed0",
    "finish-held": "20d9a0cd10fffc3e6ee04a42fb70dbc466847925e627c91b92dd81f98210014d",
    "finish-unsettled-throw": "d4f99c44a3fb342c968d2e69df15cb20ee1f34b1133825d99936d435e6911f08",
}


def reviewed_sources():
    for name, expected in REVIEWED_HOSTS.items():
        require(identity(ROOT / "tests/native" / name)["sha256"] == expected,
                f"Public C Host source changed since its fixtures were reviewed: {name}")


def build(args, producer, handoff_ref, handoff):
    reviewed_sources()
    return public_c.build(args, producer, handoff_ref, handoff, SPEC, partial(compile_consumer, spec=SPEC))


def verify_build(originals, build_ref, handoff_ref, handoff):
    reviewed_sources()
    supply = record_path(handoff["supplier"]["path"]).parent.parent
    selected_file(originals, handoff["supplier"], supply / "sdk/build.json")
    selected_file(originals, handoff["archive"], supply / "sdk/artifacts/qaplet-sdk.zip")
    producer, artifacts, _ = public_c.verify_build(originals, build_ref, handoff_ref, handoff, SPEC, driver=None)
    frozen = {row["path"]: row for row in producer["sdk_recipe"]["files"]}
    for driver in DRIVERS:
        require(fingerprint(identity(ROOT / driver)) == fingerprint(frozen[driver]),
                f"Public C SDK driver differs from the selected recipe: {driver}")
    return producer, artifacts


def run(output, supply, loader, report, lineage, originals):
    report["host"]["measurement"] = HOST_MEASUREMENT
    build_ref = identity(supply / SPEC.receipt)
    report.update(build=build_ref, evidence_directory=str(output), cases={}, host_logs=host_logs(report["commands"]))
    _, images = verify_build(originals, build_ref, report["lineage"], lineage)
    if loader:
        for image in images.values():
            image.chmod(image.stat().st_mode | 0o111)
    environment = node_environment()
    for name, case in CASES.items():
        here = output / "cases" / name
        here.mkdir(parents=True)
        if case.host != FINISH_HOST:
            (here / "fixture").mkdir()
        artifact = identity(images[case.host])
        command = supervised([*loader, artifact["path"], *case.arguments(here)], here, TIMEOUT, environment,
                             OUTPUT_LIMIT, stdio="regular-files")
        report["cases"][name] = {"artifact": artifact, "command": command, "graph": fixture_graph(here)}
    outcomes = replay(originals, report, report["lineage"], lineage, report["target"])
    passed = all(item["status"] == "pass" for group in ("ordinary", "controlled") for item in outcomes[group].values())
    report.update(status="pass" if passed else "fail", replay=outcomes)


def exit_stdout(mode, stdout):
    def unique_pairs(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "Duplicate exit Host output field")
        return result

    require(stdout.endswith(b"\n") and stdout.count(b"\n") == 1, "Expected one exit Host output record")
    observed = json.loads(stdout, object_pairs_hook=unique_pairs)
    core = {"stop": 23, "stop-thread": 23, "heap": 11, "allocation": 11}.get(mode, 0)
    reason = {"stop": 3, "stop-thread": 3, "heap": 4, "allocation": 4, "close": 0}.get(mode, 5)
    explicit = reason == 5
    root_settled = int(mode in CALLBACKS)
    expected = {
        "mode": mode,
        "exit_hooks": int(explicit),
        "core_reason": core,
        "application_reason_before_close": reason,
        "application_exit_code": (-1 if mode == "signed" else 31) if explicit else 0,
        "root_before_terminal": root_settled,
        "root_after_terminal": root_settled,
        "external_stop_joined": mode == "stop-thread",
        "actual_allocator_null": mode == "allocation",
        "host_and_second_runtime_alive": True,
        "native_quiescent_after_actual_release": True,
    }
    require(isinstance(observed, dict) and observed.keys() == expected.keys() | {STORAGE_FIELD},
            "The raw exit Host field inventory differs")
    for key, value in expected.items():
        require(type(observed[key]) is type(value) and observed[key] == value,
                f"The raw exit Host field differs: {key}")
    delta = observed[STORAGE_FIELD]
    require(type(delta) is int and -(2 ** 63) <= delta < 1024 * 1024,
            "Unexpected retained pure-JS storage after termination")
    return observed


def verify_case(originals, row, name, case, directory, launcher, target, used):
    from m3_native_matrix import check_command, check_invocation, same_actual_leaf

    here = directory / "cases" / name
    local = originals.path(str(directory)) / "cases" / name
    require(same_actual_leaf(originals.path(str(here)), local), "The exit/finish case directory was redirected")
    capture = here.with_name(name + "-capture")
    command = row["command"]
    cwd = (PureWindowsPath if target == "win-x64" else PurePosixPath)(command["cwd"])
    pid = command.get("pid")
    require(type(pid) is int and pid > 0, "The exit/finish Host command requires a positive integer PID")
    require(command["argv"] == [*launcher, row["artifact"]["path"], *case.arguments(cwd)]
            and record_path(cwd) == here and type(command["exit_code"]) is int and command["exit_code"] == 0
            and type(command["timeout_seconds"]) is int and command["timeout_seconds"] == TIMEOUT
            and type(command["max_output_bytes"]) is int and command["max_output_bytes"] == OUTPUT_LIMIT,
            "The exit/finish Host arguments, timeout, limit or exit differ")
    verify_interval(command)
    require(set(command["logs"]) == {"stdout", "stderr"}, "The exit/finish Host raw stream inventory differs")
    refs = {"stdin": command["stdin"], **command["logs"]}
    local_capture = local.with_name(capture.name)
    sizes = {}
    for key, filename in STREAMS.items():
        path, info = public_c.bound_leaf(originals, refs[key]["path"], capture / filename)
        require(same_actual_leaf(path, local_capture / filename), "The exit/finish Host capture was redirected")
        sizes[key] = info.st_size
    require(sizes["stdout"] + sizes["stderr"] <= OUTPUT_LIMIT,
            "The exit/finish Host capture exceeds the combined output budget")
    require(sizes["stdin"] == sizes["stderr"] == 0, "The exit/finish Host stdin or stderr differs")
    check_command(originals, command, passed=True)
    check_invocation(originals, command, {"stdio": "regular-files"}, target, command["cwd"])
    streams = {key: checked_file(originals, refs[key], capture / filename, used).read_bytes()
               for key, filename in STREAMS.items()}
    require(not streams["stdin"] and not streams["stderr"], "The exit/finish Host stdin or stderr differs")
    if case.host == FINISH_HOST:
        require(streams["stdout"] == f"natural finish {case.mode}: pass\n".encode(), "The finish Host output differs")
        observations = None
    else:
        observations = exit_stdout(case.mode, streams["stdout"])
    if target.startswith("darwin-"):
        for phase in ("before", "after"):
            for stream, ref in command["supervisor_cleanup"]["darwin_group"][phase]["logs"].items():
                checked_file(originals, ref, capture / f"group-{phase}.{stream}.log", used)

    graph, recorded = fixture_graph(local), row["graph"]
    require(graph["files"].keys() == recorded["files"].keys() and graph["directories"] == recorded["directories"],
            "The exit/finish Host fixture inventory differs")
    for path, ref in recorded["files"].items():
        require(same_actual_leaf(checked_file(originals, ref, here / path, used), local / path),
                "The exit/finish fixture was redirected outside the case directory")
    observed = {"directories": graph["directories"],
                "files": {path: fingerprint(ref) for path, ref in graph["files"].items()}}
    require(digest(observed) == FIXTURE_DIGESTS.get(name), "The fixture bytes differ from the reviewed exit/finish C source")
    return {"raw": refs, "graph": recorded, "observations": observations}


def contract_outcomes(probes):
    outcomes = {}
    for case_id, modes in CONTRACTS.items():
        results = {name: probes.get(name, {"status": "not_run"}) for name in modes}
        statuses = {item["status"] for item in results.values()}
        status = "fail" if "fail" in statuses else "not_run" if "not_run" in statuses else "pass"
        outcomes[case_id] = {"status": status, "modes": results}
    return outcomes


def score_strong_exit(row, contract):
    case_id = "19-strong-exit"
    required = row["cases"]
    if case_id not in required["not_run"]:
        return
    route = contract["route"]
    suite = row.get("oracle", {}).get("replayed_suites", {}).get(route["suite"], {})
    probes = row.get(contract["c_route"]["lane"], {}).get("ordinary", {})
    oracle = {name: suite.get(name, "not_run") for name in route["cases"]}
    public = {name: probes.get(name, {}).get("status", "not_run") for name in contract["c_route"]["modes"]}
    statuses = set(oracle.values()) | set(public.values())
    if "not_run" in statuses and statuses <= {"pass", "not_run"}:
        return
    required["not_run"].remove(case_id)
    if statuses == {"pass"}:
        required["pass"].append(case_id)
    else:
        required["nonpassing"][case_id] = {"fixed_node": oracle, "public_c": public}


def replay(originals, lane, handoff_ref, handoff, target):
    require((lane["schema"], lane["scope"], lane["target"]) == ("qaplet-m3-ci-lane.v1", SCOPE, target)
            and lane["formal_m3"] is False, "Select the native public C exit/finish lane")
    verify_receipt_lineage(lane, handoff_ref, handoff)
    producer, images = verify_build(originals, lane["build"], handoff_ref, handoff)
    check_ci_commit(producer, lane)
    if lane["ci"] is not None:
        require(lane["ci"]["commit"] == handoff["source"] and lane["ci"]["run_id"] == producer["ci"]["run_id"],
                "The native exit/finish case used a different workflow supply")
    directory, native_build, launcher = native_launcher(originals, lane, handoff, target)
    cases = lane["cases"]
    require(isinstance(cases, dict) and cases.keys() <= CASES.keys(), "Unexpected exit/finish C case inventory")
    groups = {"ordinary": {}, "controlled": {}}
    used = set()
    for name, case in CASES.items():
        group = groups["ordinary" if case.kind == ORDINARY else "controlled"]
        outcome = group[name] = {"kind": case.kind, "status": "not_run"}
        if name not in cases:
            continue
        row = cases[name]
        try:
            expected = native_build / ARTIFACTS / (case.host + ".com")
            require(selected_file(originals, row["artifact"], expected) == images[case.host],
                    "The case did not use the audited Ubuntu exit/finish Host")
            physical = set()
            proof = verify_case(originals, row, name, case, directory, launcher, target, physical)
            require(used.isdisjoint(physical), "Exit/finish case evidence aliases another original")
            used.update(physical)
            outcome.update(status="pass", **proof)
        except (AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
            outcome.update(status="fail", reason=str(error))
    return {**groups, "contracts": contract_outcomes({**groups["ordinary"], **groups["controlled"]})}
