#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read retained public CLI evidence for the original npm applications."""

from pathlib import Path, PurePosixPath, PureWindowsPath
import tarfile
import zipfile

from build_ape import BuildError
from evidence import read_json
from input_lock import InputLock
from m3_checkpoint_c import bound_file, selected_file, verified_input_lock, verify_host
import node_oracle
import npm_inputs
from sdk import check_package
from startup import check_ci_commit
from workflow_support import identity


ROOT = Path(__file__).resolve().parents[1]
LANES = ("commander", "clack")
# The x64 runner predates Clack's five-target route. Bind retained reports to
# its reviewed source bytes before applying the same semantic checks.
CLACK_X64_DRIVERS = {"node_clack.py": {
    "sha256": "d28dd6f5f52be6cd48397c928dbafcb008e88f42686a35c6c7eeed48338d93f8",
    "size_bytes": 11306,
}}
CLACK_PRE_PTY_DRIVER = {
    "sha256": "0e9483e37675a41953064dc1de928a388547f28f49afed5e268e892ac5ae8de7",
    "size_bytes": 11885,
}
# The R54 POSIX producer had a PTY driver but no separate evidence helper.
CLACK_PTY_DRIVER = {
    "sha256": "f7d689e10f7eafb683ce2ab7336f31aced18ba02eebc0fc347e46de0f9af0c4c",
    "size_bytes": 12044,
}
NPM_CACHE = ".cache/npm-m3-02"
REPLAY_ERRORS = (AttributeError, BuildError, EOFError, IndexError, KeyError, OSError, RuntimeError,
                 TypeError, ValueError, npm_inputs.InputError, tarfile.TarError, zipfile.BadZipFile)


def routes(targets):
    # The execution readers already use the matrix's raw command helpers.
    from clack_acceptance import CASES, TARGETS
    from commander_acceptance import selected_cases

    result = {}
    for target in targets:
        for case in selected_cases(target):
            route = result.setdefault(case.case_id, {"lane": "commander", "cases": {}})
            route["cases"].setdefault(target, []).append(case.name)
    result["41-clack-app"] = {"lane": "clack", "cases": {
        target: [case for case in CASES if target != "win-x64" or case != "sigterm"]
        for target in TARGETS
    }}
    return result


def verify_npm_receipt(originals, report, source, command, checked=None):
    from m3_native_matrix import require, same

    network = "explicit_fetch" if command == "fetch" else "disabled"
    require(type(report["schema_version"]) is int
            and (report["schema_version"], report["status"], report["command"], report["source_commit"],
             report["network"], report["install_scripts"])
            == (1, "pass", command, source, network, "not_run"),
            f"npm {command} receipt is not bound to the selected source and input policy")
    for field, path in (("lock", npm_inputs.LOCK), ("recipe", Path(npm_inputs.__file__))):
        actual = identity(originals.path(report[field]["path"]))
        require(actual["sha256"] == report[field]["sha256"] and same(actual, identity(path)),
                f"npm {command} used a different {field}")
    if checked is not None:
        require(all(report[key] == checked[key] for key in ("packages", "graph")),
                f"npm {command} package graph differs from the acquired originals")


def read_inputs(originals, selection, supply, producer):
    from m3_native_matrix import CI_SUPPLY, recorded_path, require, same

    require(supply.get("schema") == CI_SUPPLY, "Original npm applications require the matching Ubuntu CI supply")
    oracle_ref, npm_ref = selection.get("oracle_acquisition"), selection.get("npm_acquisition")
    require(oracle_ref and npm_ref, "Select independent signed Oracle and npm acquisition originals")
    acquired = originals.read(oracle_ref)
    oracle_lock = read_json(node_oracle.LOCK)
    lock_ref = identity(node_oracle.LOCK)
    require(same(lock_ref, acquired["lock"]), "Oracle acquisition used a different lock")
    originals.file(acquired["lock"])
    npm = originals.read(npm_ref)
    verify_npm_receipt(originals, npm, supply["source"], "fetch")
    npm_lock = npm_inputs.read_lock(npm_inputs.LOCK)
    checked_npm = {}
    npm_cache = originals.path(str(recorded_path(npm["invocation"]["cwd"]) / NPM_CACHE))
    npm_inputs.verify(npm_lock, npm_cache, checked_npm)
    require(all(npm[key] == checked_npm[key] for key in ("packages", "graph")),
            "npm acquisition package graph differs from the acquired originals")

    require((producer["report_kind"], producer["scope"], producer["status"], producer["host"]["os"])
            == ("qaplet-sdk", "build", "pass", "Linux")
            and producer["controlled_probe"] is False and producer["sdk_recipe"]["working_tree_dirty"] is False
            and producer["sdk"]["sha256"] == supply["sdk"] and producer["sdk"]["recipe_id"] == supply["recipe"]
            and same(producer["package"], supply["archive"]),
            "Original applications require the exact clean, audited Ubuntu SDK supply")
    verified_input_lock(originals, producer)
    check_package(producer, originals.file(supply["archive"]).parent)
    cli, = [artifact for artifact in producer["artifacts"] if artifact["name"] == "qaplet"]
    require(cli["audit"]["status"] == "pass" and same(cli, supply["primary_artifacts"][0]),
            "Original applications require the audited Ubuntu CLI")
    return acquired, oracle_lock, lock_ref, npm_lock, checked_npm


def replay_native_lane(originals, reference, lane_name, target, selection, supply, producer):
    from m3_native_matrix import recorded_path, require, same, validate_loader

    lane = originals.read(reference)
    require((lane["schema"], lane["scope"], lane["target"], lane["status"])
            == ("qaplet-m3-ci-lane.v1", lane_name, target, "pass")
            and lane["formal_m3"] is False and type(lane["exit_code"]) is int and lane["exit_code"] == 0,
            "Select the passing original npm application CI lane")
    require(all(lane[key] == supply[key] for key in ("source", "recipe", "sdk")),
            "Application lane source, recipe or SDK differs")
    # The direct Windows PE route returns before consuming a loader manifest.
    if target != "win-x64" or "input_lock" in lane:
        require(lane["input_lock"] == InputLock().identity(), "Application lane toolchain lock differs")
    check_ci_commit(producer, lane)
    require(lane["ci"]["commit"] == supply["source"]
            and all(lane["ci"][key] == producer["ci"][key] for key in ("run_id", "workflow")),
            "Application lane came from a different workflow supply")
    for name, selected in (("lineage", selection["handoff"]), ("producer", supply["supplier"]),
                           ("archive", supply["archive"]), ("product", supply["primary_artifacts"][0]),
                           ("oracle_acquisition", selection["oracle_acquisition"]),
                           ("npm_acquisition", selection["npm_acquisition"])):
        require(same(lane[name], selected), f"Application lane used a different {name}")
        originals.file(lane[name])

    result = recorded_path(lane["result"]["path"])
    directory = result.parent if lane_name == "commander" else result.parent.parent
    expected = "commander.json" if lane_name == "commander" else "wizard/clack.json"
    bound_file(originals, reference, directory / "lane.json")
    receipt = read_json(selected_file(originals, lane["result"], directory / expected))
    require(receipt["status"] == lane[lane_name + "_status"] == "pass", "Application report did not pass")

    invocation, = lane["invocations"]
    require(type(invocation["exit_code"]) is int and invocation["exit_code"] == 0,
            "Application driver did not exit successfully")
    argv = invocation["argv"]
    script = recorded_path(argv[1])
    workspace = script.parent.parent
    script_name = "commander_acceptance.py" if lane_name == "commander" else "node_clack.py"
    path_kind = PureWindowsPath if target == "win-x64" else PurePosixPath
    python = path_kind(argv[0])
    require(python.is_absolute() and python.name.startswith("python") and path_kind(argv[1]).is_absolute()
            and script == workspace / "scripts" / script_name,
            "Application driver is outside the native source tree")
    host = lane["host"]
    host_logs = {}
    for command in lane["commands"]:
        for stream in ("stdout", "stderr"):
            path = command[stream + "_log"]
            host_logs[recorded_path(path).name] = {**identity(originals.path(path)), "path": path}
    verify_host(originals, {**lane, "host_logs": host_logs}, directory, workspace, target)
    require(all(receipt["host"][key] == host[key]
                for key in ("os", "cpu", "execution_arch", "kernel", "page_size", "execution_mode", "measurement")),
            "Application result host differs from the measured native runner")
    loader = lane["loader"]
    if target == "win-x64":
        require(loader == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Windows application lane requires direct PE execution")
        loader = None
    validate_loader(originals, target, host, supply, loader, lane.get("loader_manifest"))
    require(receipt.get("loader") == ({key: loader[key] for key in ("path", "sha256", "size_bytes")} if loader else None),
            "Application result ran with a different native loader")
    return lane, receipt, result, directory, argv, workspace, loader


def replay(originals, reference, lane_name, target, selection, supply, producer, inputs):
    from m3_native_matrix import recorded_path, require, same, verify_profile_probe, verify_signed_acquisition

    acquired, oracle_lock, lock_ref, npm_lock, checked_npm = inputs
    lane, receipt, result, directory, argv, workspace, loader = replay_native_lane(
        originals, reference, lane_name, target, selection, supply, producer)
    source, archive, cli = lane["source"], lane["archive"], lane["product"]
    launcher = [loader["path"]] if loader else []
    oracle_cache = ".cache/node-oracle/" + oracle_lock["version"]
    acquisition = lane["oracle_acquisition"]
    oracle = receipt["oracle"]
    signed = {"lock": lock_ref, "acquisition": {"signature": acquired["signature"]}}
    selected = verify_signed_acquisition(originals, acquisition, signed, oracle_lock, target, historical=False)
    require(same(oracle["archive"], selected), "Application used a different signed Node archive")
    originals.oracle_executable(oracle["archive"], oracle["executable"], oracle_lock["targets"][target])
    node = [oracle["executable"]["path"], *oracle_lock["flags"]]
    product = [*launcher, cli["path"], "run", "--compat=node"]
    lock_sha = identity(npm_inputs.LOCK)["sha256"]
    if lane_name == "commander":
        import commander_acceptance

        raw = directory / "commander-raw"
        require((receipt["product"], receipt["product_inputs"], receipt["acquisition"], receipt["flags"], receipt["sdk"])
                == (cli, lane["producer"], acquisition, oracle_lock["flags"],
                    {"recipe_id": lane["recipe"], "sha256": lane["sdk"]}),
                "Commander used a different CLI, SDK or signed Node input")
        names = (Path(commander_acceptance.__file__), commander_acceptance.APP, commander_acceptance.IMPORTS)
        verify_source_files(originals, workspace, receipt["fixtures"], names)
        expected = ["--target", target, "--report", lane["result"]["path"],
                    "--cli", cli["path"], "--product-inputs", lane["producer"]["path"]]
        if launcher:
            expected += ["--loader", *launcher]
        expected += ["--oracle-cache", oracle_cache, "--oracle-acquisition", acquisition["path"],
                     "--npm-cache", NPM_CACHE, "--retain-case-workspaces"]
        require([value.replace("\\", "/") for value in argv[2:]] ==
                [value.replace("\\", "/") for value in expected],
                "Commander driver argv differs from the selected inputs")
        require(type(receipt["npm"]["exit_code"]) is int and receipt["npm"]["exit_code"] == 0,
                "Commander npm materialization failed")
        verify_offline_npm(originals, receipt["npm"]["receipt"], raw / "npm-materialize.json",
                           raw / "package-inputs", source, "materialize", checked_npm)
        npm_inputs.verify_materialized(originals.path(str(raw / "package-inputs")), npm_lock, lock_sha)
        verify_profile_probe(originals, oracle, oracle_lock, target, raw / "oracle-profile")
        cases = commander_acceptance.replay_cases(originals, receipt, originals.path(str(raw)), target,
                                                   node, product, npm_lock)
    else:
        import clack_acceptance

        work = result.parent
        require((receipt["cli"], receipt["sdk_zip"], receipt["sdk_report"], receipt["source_commit"], receipt["sdk_recipe"])
                == (cli, archive, lane["producer"], source, lane["recipe"]),
                "Clack used a different CLI, source or SDK")
        require((oracle["acquisition"], oracle["target"], oracle["flags"], oracle["profile"])
                == (acquisition, target, oracle_lock["flags"], oracle_lock["profile"]) and same(oracle["lock"], lock_ref),
                "Clack used a different signed Node input")
        verify_clack_drivers(originals, workspace, receipt["drivers"], target,
                             historical=CLACK_X64_DRIVERS if target in ("linux-x64", "win-x64") else None)
        expected = ["--ci-supply", "--supply", str(recorded_path(lane["lineage"]["path"]).parent),
                    "--work", str(work), "--npm-cache", NPM_CACHE, "--oracle-cache", oracle_cache,
                    "--oracle-acquisition", str(recorded_path(acquisition["path"]))]
        require([value.replace("\\", "/") for value in argv[2:]] == expected,
                "Clack driver argv differs from the selected inputs")
        for field, name, command in (("npm_inputs", "npm-inputs.json", "materialize"),
                                     ("npm_replay", "npm-inputs-replayed.json", "verify")):
            verify_offline_npm(originals, receipt[field], work / name, work / "app", source, command, checked_npm)
        actual_work = originals.path(str(work))
        fixtures = ROOT / "tests/fixtures/node-clack"
        npm_inputs.verify_materialized(actual_work / "app", npm_lock, lock_sha,
                                       case_files={name: identity(fixtures / name) for name in clack_acceptance.FIXTURES})
        verify_profile_probe(originals, oracle, oracle_lock, target, work / "oracle-profile")
        cases = clack_acceptance.replay_cases(originals, receipt, actual_work, target, node, product, lane["host"], ROOT)
    require(cases == lane["verified_cases"], "Application case summaries differ from raw replay")
    return {"status": "pass", "result": lane["result"], "host": lane["host"], "verified_cases": cases}


def verify_clack_drivers(originals, workspace, references, target, *, historical=None, product_source=None):
    from m3_native_matrix import require, same
    from node_clack import CLACK_DRIVERS, driver_names

    require(bool(references), "Missing Clack driver inventory")
    selected = references[0]
    if any(same(selected, old) for old in (CLACK_X64_DRIVERS["node_clack.py"], CLACK_PRE_PTY_DRIVER)):
        names = CLACK_DRIVERS
    elif same(selected, CLACK_PTY_DRIVER):
        names = CLACK_DRIVERS if target == "win-x64" else (*CLACK_DRIVERS, "node_tty_pty.py")
    else:
        require(same(selected, identity(ROOT / "scripts/node_clack.py")), "Unsupported Clack driver identity")
        names = driver_names(target)
    require(len(references) == len(names), "Clack driver inventory differs")
    verify_source_files(originals, workspace, references, [ROOT / "scripts" / name for name in names],
                        historical=historical, product_source=product_source)


def verify_source_files(originals, workspace, references, expected, *, historical=None, product_source=None):
    from m3_native_matrix import require, same

    source = product_source if product_source is not None else originals.product_checkout
    for reference, local in zip(references, expected, strict=True):
        relative = local.relative_to(ROOT)
        selected_file(originals, reference, workspace / relative.as_posix())
        archived = (historical or {}).get(local.name)
        require(same(reference, identity(source / relative))
                or (archived is not None and same(reference, archived)),
                f"Application fixture or driver differs from fixed source: {local.name}")


def verify_offline_npm(originals, reference, path, materialized, source, command, checked_npm):
    from m3_native_matrix import recorded_path, require

    report = read_json(selected_file(originals, reference, path))
    verify_npm_receipt(originals, report, source, command, checked_npm)
    require(recorded_path(report["materialized"]) == materialized,
            f"npm {command} references a different application tree")
