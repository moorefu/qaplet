# SPDX-License-Identifier: MIT
"""Bind targeted M3 lane receipts to the uploaded originals without replaying products."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace

from ci_full import require
import ci_profiles
import m3_groups
from m3_groups import target_lanes
import m3_native_matrix as matrix
from node_oracle import TARGETS
from startup import ci_facts
from workflow_support import identity, parse_evidence_json, write_json


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "Invalid targeted SHA-256")
    return value


def inputs(jobs):
    plan = jobs["m3-plan"]["outputs"]
    groups = plan["m3_groups"].split(",")
    full = plan["m3_mode"] != "targeted"
    supply, oracle = (jobs[name]["outputs"] for name in ("supply", "oracle-inputs"))
    ids = {"m3-ubuntu-supply": supply.get("artifact-id"), "m3-ubuntu-sdk": supply.get("sdk-artifact-id"),
           "m3-ubuntu-c-supply": supply.get("c-artifact-id"), "m3-oracle-inputs": oracle.get("artifact-id")}
    if full or "applications" in groups:
        ids["m3-npm-inputs"] = supply.get("npm-artifact-id")
    if full or "sdk" in groups:
        ids["m3-typescript-inputs"] = oracle.get("typescript-artifact-id")
    require(all(isinstance(i, str) and re.fullmatch("[1-9][0-9]*", i) for i in ids.values())
            and len(set(ids.values())) == len(ids), "Missing or repeated M3 input artifact")
    return ids


def binding(jobs, commit, target, runner, **matrix_metadata):
    """Bind one targeted host row.

    Planner rows carry execution metadata such as ``os``, ``arch``, ``status``
    and ``required``.  The provider identity only needs the target and runner,
    so accept the remaining row fields explicitly at this boundary instead of
    making callers strip planner metadata.
    """
    allowed = {"os", "arch", "status", "required", "reason", "restore_task"}
    require(set(matrix_metadata) <= allowed, "Unknown targeted matrix metadata")
    plan, supply = (jobs[name]["outputs"] for name in ("m3-plan", "supply"))
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    require(all(re.fullmatch("[1-9][0-9]*", i) for i in (run, attempt)) and commit
            and plan["m3_mode"] == "targeted", "Missing targeted run identity")
    profile = plan["validation_profile"]
    require(plan["scope"] == "development" and plan["policy_version"] == str(ci_profiles.VERSION),
            "Wrong targeted policy or scope")
    selected = target_lanes(profile, target, plan["m3_groups"].split(","))
    return dict(schema="qaplet-m3-targeted.v3", validation_profile=profile, plan_scope="development",
                policy_version=ci_profiles.VERSION, source=commit, target=target, runner=runner,
                run_id=run, run_attempt=attempt, plan_id=digest(plan["plan_id"]), inputs=inputs(jobs),
                lineage=digest(supply["lineage-sha256"]),
                crypto=digest(supply["crypto-sha256"]) if plan["run_crypto"] == "true" and target in ("linux-x64", "win-x64") else None,
                groups=dict.fromkeys(selected, "pass"))


def lanes(binding):
    selected = target_lanes(binding["validation_profile"], binding["target"], binding["groups"])
    return {f"{group}/{lane}": (group, lane) for group, names in selected.items() for lane in names}


def check_crypto(receipt, output, expected, supply, sealed):
    from m3_ci import CRYPTO_APPS, LOADER_MANIFEST, require_identity

    output = output.resolve()
    loader = receipt.get("loader", {})
    if receipt["target"] == "win-x64":
        require(loader == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                "Wrong Crypto Windows launch route")
        prefix = []
    else:
        require(receipt["target"] == "linux-x64" and loader.get("os") == "Linux"
                and loader.get("arch") == "x86_64" and loader.get("path"), "Missing Crypto Linux loader")
        manifest = supply / LOADER_MANIFEST
        require_identity(manifest, sealed["loaders"])
        helpers = parse_evidence_json(manifest.read_bytes())
        matches = [h for h in helpers["helpers"] if (h["os"], h["arch"]) == ("Linux", "x86_64")]
        require(helpers.get("schema_version") == 1 and helpers.get("report_kind") == "ape-loaders"
                and helpers.get("status") == "pass" and len(matches) == 1
                and matches[0]["file"] == "ape-x86_64.elf", "Wrong Crypto loader manifest")
        observed = require_identity(manifest.parent / matches[0]["file"], matches[0])
        require(observed.items() <= loader.items(), "Wrong Crypto loader identity")
        prefix = [observed["path"]]
    checks = receipt.get("crypto_preview", {})
    names = ("app-host.com", *CRYPTO_APPS)
    require(CRYPTO_APPS and set(checks) == set(names), "Incomplete Crypto executions")
    manifest = "".join(digest(checks[n]["sha256"]) + "  " + n + "\n" for n in names)
    require(hashlib.sha256(manifest.encode("ascii")).hexdigest() == expected, "Wrong Crypto execution manifest")
    for name, value in CRYPTO_APPS.items():
        app = checks[name]
        cmd = app.get("command", {})
        stdout = output / (name + ".stdout.log")
        stderr = output / (name + ".stderr.log")
        require(cmd.get("timed_out") is False and type(cmd.get("exit_code")) is int and cmd["exit_code"] == 0
                and cmd.get("argv") == [*prefix, app["path"]] and Path(app["path"]).name == name
                and cmd.get("cwd") == str(output) and cmd.get("stdout_log") == str(stdout)
                and cmd.get("stderr_log") == str(stderr) and cmd.get("timeout_seconds") == 30
                and stdout.read_bytes().splitlines() == [value.encode("ascii")]
                and not stderr.stat().st_size, "Failed Crypto execution " + name)


def child_result(receipt, key, path):
    require(receipt.get(key) == identity(path), "Wrong targeted original " + str(path))
    return parse_evidence_json(path.read_bytes())


def check_invocations(receipt, steps):
    require(type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0,
            "Unsuccessful targeted driver")
    commands = receipt.get("invocations")
    require(isinstance(commands, list) and len(commands) == len(steps), "Incomplete targeted driver")
    for command, (argv, code) in zip(commands, steps, strict=True):
        expected = list(map(str, argv))
        actual = command.get("argv")
        require(type(command.get("exit_code")) is int and command["exit_code"] == code
                and isinstance(actual, list) and len(actual) == len(expected), "Wrong targeted command or exit")
        # Only these two Oracle inputs retain CLI spelling while groups.json stores resolved paths.
        for i, value in enumerate(expected):
            if actual[i] == value:
                continue
            require(i > 0 and expected[i - 1] in ("--cache", "--acquisition")
                    and Path(value).is_relative_to(matrix.ROOT)
                    and actual[i] == str(Path(value).relative_to(matrix.ROOT)), "Wrong targeted command argument")


def check_startup(receipt, output, supply, sealed, loader):
    import startup
    from foundation import decode
    from m3_ci import BOOTSTRAP, require_identity

    build = supply / BOOTSTRAP
    path = output / "startup.json"
    host = receipt["host"]
    directory = Path(loader["path"]).parent if loader else supply / "loaders"
    argv = [sys.executable, matrix.ROOT / "scripts/startup.py", "run",
            "--expected-os", host["os"], "--expected-arch", host["execution_arch"],
            "--runner-label", host["runner_label"], "--loader-dir", directory,
            "--build-report", build, "--artifact-dir", supply / "startup/artifacts", "--report", path]
    check_invocations(receipt, [(argv, 0)])
    item = child_result(receipt, "result", path)
    require(item["status"] == "pass" and item["controlled_probe"] is False
            and item["ci"] == receipt["ci"] and item["host"] == receipt["host"]
            and item["producer_report"] == require_identity(build, sealed["bootstrap"]),
            "Wrong targeted startup source")
    artifacts = {entry["name"]: entry for entry in parse_evidence_json(build.read_bytes())["artifacts"]}
    try:
        startup.validate_startup(item, artifacts)
    except startup.BuildError as error:
        raise ValueError(str(error)) from error
    prefix = []
    if loader:
        require(loader.items() <= item["loader"].items()
                and item["loader"]["sha256_after"] == loader["sha256"], "Wrong startup loader")
        prefix.append(loader["path"])
    else:
        require(item["loader"] == receipt["loader"], "Wrong startup Windows launch route")
    directory = Path(item["evidence_directory"])
    require(directory.parent == output / "evidence", "Wrong startup capture directory")
    for case, (case_id, name, arguments, _) in zip(item["cases"], startup.CASES, strict=True):
        command, = case["commands"]
        binary = require_identity(supply / "startup/artifacts" / (name + ".com"), artifacts[name])
        require(case["case_id"] == case_id and binary.items() <= case["artifact"].items()
                and command["argv"] == [*prefix, binary["path"], *arguments]
                and type(command["exit_code"]) is int and command["timed_out"] is False
                and case["actual"]["timed_out"] is False, "Wrong startup command " + case_id)
        for stream in ("stdout", "stderr"):
            log = directory / f"{case_id}.{stream}.log"
            require(command[stream + "_log"] == str(log) and decode(log.read_bytes()) == case["actual"][stream],
                    "Wrong startup output " + case_id)


def check_workload(receipt, output, supply, supply_map, launch, loader, manifest):
    import sdk_node_endurance as endurance

    run = output / "run/report.json"
    verified = output / "verified.json"
    producer = supply / "endurance/report.json"
    profile, mode = receipt["validation_profile"], receipt["scope"]
    count = m3_groups.development_workload(profile, mode, receipt["workload"])["count"]
    role = ["--development-profile", profile]
    driver = [sys.executable, matrix.ROOT / "scripts/sdk_node_endurance.py"]
    execute = [*driver, "run", "--producer", producer, *launch, "--output-dir", run.parent,
               "--mode", mode, "--count", count, "--timeout", "1200", *role]
    verify = [*driver, "verify-run", "--run", run, "--report", verified, "--expect-source", receipt["source"],
              "--expect-handoff", receipt["lineage"]["sha256"], "--path-map", supply_map, *role]
    check_invocations(receipt, [(execute, 0), (verify, 0)])
    observed = parse_evidence_json(run.read_bytes())
    require(observed["producer"] == identity(producer) and observed["loader"] == loader
            and observed.get("loader_manifest") == manifest, "Wrong targeted workload inputs")
    result = child_result(receipt, "result", verified)
    actual = endurance.inspect_run(run, endurance.path_resolver([supply_map]), expected_source=receipt["source"],
                                   expected_handoff=receipt["lineage"]["sha256"], development_profile=profile)
    require(result == actual and all(actual[key] == receipt[key] for key in ("source", "sdk", "recipe"))
            and all(actual["host"][key] == receipt["host"][key] for key in ("os", "execution_arch", "page_size"))
            and m3_groups.development_workload(profile, mode, actual) == receipt["workload"],
            "Wrong targeted workload replay")


def check_oracle(receipt, output, originals, sealed, acquisition, supply, cache, launch, loader, manifest):
    import m3_ci

    target = receipt["target"]
    suites = m3_groups.oracle_suites(receipt["feedback_group"], target)
    statuses = dict.fromkeys(suites, "pass")
    selection = output / "selection.json"
    source = Path(acquisition["path"])
    evaluate = m3_ci.oracle_evaluation(output, supply, sealed, originals.read(acquisition), source, cache,
                                        targeted=True)
    cli = supply / m3_ci.CLI
    collect = [sys.executable, matrix.ROOT / "scripts/m3_native_matrix.py", "oracle", "--target", target,
               "--handoff", supply / m3_ci.LINEAGE, "--cli", cli, *launch, "--cache", cache,
               "--acquisition", source, "--output-dir", output / "oracle"]
    for suite in suites:
        collect.extend(("--suite", suite))
    # The matrix is deliberately partial for a single selected group.
    check_invocations(receipt, [(collect, 0), (evaluate, 1)])
    index = child_result(receipt, "result", output / "oracle/index.json")
    require(index["cli"] == m3_ci.require_identity(cli, sealed["primary_artifacts"][0])
            and index["loader"] == loader and index.get("loader_manifest") == manifest
            and receipt["oracle_suites"] == index["suite_statuses"] == statuses
            and index["suites"].keys() == statuses.keys() and index.get("scope") is None
            and index["handoff"] == receipt["lineage"] and index["acquisition"] == acquisition,
            "Wrong targeted Oracle suite selection")
    replay = child_result(receipt, "raw_replay", output / "matrix.json")
    require(replay["scope"] == "ci-partial" and replay["status"] == "incomplete" and "error" not in replay
            and replay["selection"] == identity(selection)
            and parse_evidence_json(selection.read_bytes()) == dict(schema="qaplet-m3-native-selection.v1",
                handoff=receipt["lineage"], oracle_acquisition=acquisition, native={target: {"oracle": receipt["result"]}}),
            "Wrong targeted Oracle replay")
    row, = [r for r in replay["native"] if r["target"] == target]
    inventory = matrix.catalog()
    slot, = [r for r in inventory["native"] if r["target"] == target]
    actual = {"cases": {"not_run": list(slot["case_ids"]), "pass": [], "nonpassing": {}}}
    matrix.replay_target_oracle(originals, receipt["result"], target, receipt["lineage"], sealed,
                                inventory, actual, acquisition)
    m3_groups.check_observations(target, inventory, suites, actual, {})
    observed = actual["oracle"]
    require(not row.get("oracle_error") and not observed["errors"] and not actual["cases"]["nonpassing"]
            and row["oracle"]["replayed_suites"] == observed["replayed_suites"]
            and row["cases"]["pass"] == receipt["verified_cases"] == actual["cases"]["pass"]
            and receipt["verified_cases"] and not row["oracle"]["errors"] and not row["cases"]["nonpassing"]
            and observed["replayed_suites"].keys() == statuses.keys()
            and all(cases and set(cases.values()) == {"pass"} for cases in observed["replayed_suites"].values()),
            "Incomplete targeted Oracle executions")


def windows_cli_contracts(output, cli):
    """Collect the SDK's Windows cases without launching a process or changing module globals."""
    import sdk_cli

    cases = {}

    def collect(args, report, directory, name, argv, code, expected, stderr=b"", **options):
        cases["qaplet-cli." + name] = (list(map(str, argv)), code, expected, stderr, options.get("null_stdin"))
        report["cases"].append({})  # check_child_channels annotates the controlled case.

    options = SimpleNamespace(timeout=30)
    sdk_cli.check_child_channels(options, {"cases": []}, output, [], cli, cli.parent / "qaplet-host.com",
                                 emit=collect, windows=True)
    sdk_cli.check_windows_null_stdin(options, {"cases": []}, output, cli, cli.parent / "sdk/modules", emit=collect)
    return cases


def check_console(records, output, cli):
    from m3_tty import BRIDGE, CONSOLE_LOGS, CONSOLE_MODES
    from sdk_cli import digest as stream_digest

    def completed(command, argv, code):
        return (command.get("argv") == argv and command.get("timed_out") is False
                and type(command.get("exit_code")) is int and command["exit_code"] == code)

    m3_groups.check_console(records)
    contracts = windows_cli_contracts(output, cli)
    fixture = cli.parent / "sdk/node-stdio/windows-cli.mjs"
    commands = []
    for case in records["cases"]:
        name = case["case_id"]
        if name.startswith("qaplet-cli."):
            argv, code, stdout, stderr, access = contracts[name]
            cwd = output / name.removeprefix("qaplet-cli.")
            command, = case["commands"]
            commands.append(command)
            require(completed(command, argv, code) and command["cwd"] == str(cwd)
                    and command["timeout_seconds"] == 30 and type(case["expected"]["exit_code"]) is int
                    and case["expected"]["exit_code"] == code and case["expected"]["stderr_contains"] is False,
                    "Wrong Windows CLI execution " + name)
            if access:
                require(case["stdin"] is None and case["native"]["stdin"] == "Windows NUL"
                        and case["native"]["access"] == access, "Wrong Windows CLI NUL access " + name)
            for stream, expected in (("stdout", stdout), ("stderr", stderr)):
                log = cwd / (stream + ".log")
                require(command[stream + "_log"] == str(log) and log.resolve().is_relative_to(output)
                        and log.read_bytes() == expected and stream_digest(expected) ==
                        case["actual"][stream] == case["expected"][stream], "Wrong Windows CLI output " + name)
            continue
        cwd = output / name
        trace = case["trace"]
        mode = name.rsplit("-", 1)[1]
        argv = [str(cli.resolve()), "run", "--compat=node", str(fixture.resolve()), "--", mode]
        require(case["cwd"] == str(cwd) and case["artifact"] == identity(cli)
                and case["fixtures"] == [identity(fixture)], "Wrong console CLI")
        if name.startswith("windows-console-"):
            original = parse_evidence_json((cwd / "console.json").read_bytes())
            screen = (cwd / "screen.bin").read_bytes()
            require(trace == original and completed(original, argv, 0) and completed(trace, argv, 0)
                    and original["supervisor_killed"] is False and original["terminal_restored"] is True
                    and original["borrower_usable"] is True and b"CLACK-BORROWER" in screen
                    and b"windows-cli-pass" in screen, "Failed private console " + name)
        else:
            gate = ["--input-gate"] if mode in ("menu", "destroy") else []
            bridge = [sys.executable, str((matrix.ROOT / BRIDGE).resolve()), *gate, *argv]
            state = parse_evidence_json((cwd / CONSOLE_MODES).read_bytes())
            before, active, after = state["before_raw_after"]
            restored = before == after == [503, 15, 15, 437, 1252] and all(
                type(x) is int for values in (before, after) for x in values)
            raw_observed = active is None and not gate or (
                isinstance(active, list) and len(active) == 5 and
                all(type(x) is int and 0 <= x <= 0xffffffff for x in active) and not active[0] & 7)
            cleanup = trace["cleanup"]
            stdout_log, stderr_log = (cwd / filename for filename in CONSOLE_LOGS)
            raw = stdout_log.read_bytes()
            title = b"\x1b]0;" + sys.executable.encode("utf-8")
            raw = raw.replace(title + b"\x07", b"").replace(title + b"\x1b\\", b"")
            raw = raw.replace(b"\x1b[?25h", b"").replace(b"\x1b[?25l", b"")
            require(completed(trace, bridge, 0) and completed(state, argv, 0) and restored and raw_observed
                    and trace["cwd"] == str(cwd) and trace["timeout_seconds"] == 18 and not trace["error"]
                    and cleanup.keys() == {"process_reaped", "pseudoconsole_closed", "handles_closed", "reader_finished"}
                    and all(value is True for value in cleanup.values()) and trace["stdout_log"] == str(stdout_log)
                    and trace["stderr_log"] == str(stderr_log) and not stderr_log.read_bytes()
                    and b"windows-cli-pass" in raw and b"tty:borrower" in raw, "Failed ConPTY CLI " + name)
    require(commands == records["commands"], "Wrong console commands")


class LaneReplay:
    """Read each selected operation's originals on the host that ran it."""

    def __init__(self, supply, sealed, provided):
        self.supply = supply
        self.sealed = sealed
        self.inputs = {key: Path(value) for key, value in provided.items()}
        source = matrix.recorded_path(sealed["supplier"]["path"]).parent.parent
        self.supply_map = f"{source}={supply.as_posix()}"
        self.originals = matrix.Originals([self.supply_map])
        self.acquisition = None

    def signed_inputs(self):
        if not self.acquisition:
            from m3_signals_cli import map_signed_originals
            source = self.inputs["oracle_receipt"]
            self.acquisition = identity(source)
            map_signed_originals(self.originals, source, self.inputs["oracle_cache"])
            lock = self.originals.read(self.acquisition)["lock"]["path"]
            roots = {self.sealed["workspace"], str(matrix.recorded_path(lock).parent.parent)}
            self.originals.maps.extend((root, matrix.ROOT.as_posix()) for root in sorted(roots))
            self.originals.maps.sort(key=lambda pair: len(pair[0]), reverse=True)
        return self.acquisition

    def check(self, receipt, output):
        import m3_ci
        import m3_application_evidence as applications

        lane, target = receipt["scope"], receipt["target"]
        if lane in ("startup", "oracle", *m3_groups.LANES["endurance"]):
            supply, sealed = self.supply, self.sealed
            require(receipt["lineage"] == identity(supply / m3_ci.LINEAGE), "Wrong targeted handoff")
            loader = manifest = None
            launch = []
            if target == "win-x64":
                require(receipt["loader"] == {"status": "not_applicable", "route": "Windows PE CreateProcess"},
                        "Wrong targeted Windows launch route")
            else:
                portable = target == "linux-arm64" and receipt["host"]["page_size"] == 65536
                if target == "linux-arm64" and not portable:
                    loader = m3_ci.require_identity(supply / "official-arm64" / m3_ci.ARM_LOADER,
                                                    sealed["official_arm_loader"])
                else:
                    path = supply / m3_ci.LOADER_MANIFEST
                    bundle = m3_ci.require_identity(path, sealed["loaders"])
                    entry, = [h for h in parse_evidence_json(path.read_bytes())["helpers"]
                              if (h["os"], h["arch"]) == TARGETS[target]]
                    loader = m3_ci.require_identity(path.parent / entry["file"], entry)
                    if target.startswith("darwin-") or (portable and lane == "oracle"):
                        manifest = bundle
                require(loader.items() <= receipt["loader"].items(), "Wrong targeted loader")
                launch = ["--loader", loader["path"]]
                if manifest:
                    launch.extend(("--loader-manifest", manifest["path"]))
            if lane == "startup":
                return check_startup(receipt, output, supply, sealed, loader)
            if lane == "oracle":
                return check_oracle(receipt, output, self.originals, sealed, self.signed_inputs(),
                                    supply, self.inputs["oracle_cache"], launch, loader, manifest)
            return check_workload(receipt, output, supply, self.supply_map, launch, loader, manifest)
        if lane in applications.LANES:
            selection = dict(handoff=receipt["lineage"], oracle_acquisition=self.signed_inputs(),
                             npm_acquisition=identity(self.inputs["npm_receipt"]))
            producer = self.originals.read(self.sealed["supplier"])
            inputs = applications.read_inputs(self.originals, selection, self.sealed, producer)
            replay = applications.replay(self.originals, identity(output / "lane.json"), lane, target,
                                         selection, self.sealed, producer, inputs)
            require(replay["status"] == "pass" and replay["verified_cases"], "Missing application executions")
            return
        readers = {**m3_ci.NATIVE_PUBLIC_CASES, "signals-cli": m3_ci.m3_signals_cli,
                   "numeric-nan-profile": m3_ci.m3_numeric_nan_profile, "typed-capabilities": m3_ci.m3_typed_capabilities}
        require(receipt.get("evidence_directory") == str(output) and receipt.get("workspace") == str(matrix.ROOT),
                "Wrong targeted public evidence directory")
        kwargs = {}
        if lane in ("numeric-nan-profile", "package-cache-files", "typed-capabilities"):
            kwargs["acquisition"] = self.signed_inputs()
        if lane == "typed-capabilities":
            kwargs.update(typescript_acquisition=identity(self.inputs["typescript_receipt"]),
                          typescript_archive=identity(self.inputs["typescript_archive"]))
        replay = readers[lane].replay(self.originals, receipt, receipt["lineage"], self.sealed, target, **kwargs)
        require(json.loads(json.dumps(replay)) == receipt["replay"], "Targeted raw replay differs for " + lane)
        if lane == "stdio-c" and target == "win-x64":
            check_console(receipt["console_cli"], output, self.supply / m3_ci.CLI)


def summarize(root, jobs, target, runner, archive_id, archive_digest):
    root = root.resolve()
    ci = ci_facts()
    require(ci and ci["runner_os"] == ("macOS" if target.startswith("darwin-") else TARGETS[target][0])
            and ci["runner_arch"] == ("ARM64" if target.endswith("-arm64") else "X64"),
            "Wrong targeted runner")
    summary = binding(jobs, ci["commit"], target, runner)
    lineage = root / "supply/lineage.json"
    sealed = parse_evidence_json(lineage.read_bytes())
    lineage_id = identity(lineage)
    require(lineage_id["sha256"] == summary["lineage"] and sealed["source"] == summary["source"]
            and sealed["status"] == "pass" and sealed["schema"] == "qaplet-m3-ci-supply.v1",
            "Wrong targeted supply")
    common = dict(source=sealed["source"], sdk=digest(sealed["sdk"]), recipe=digest(sealed["recipe"]),
                  lineage=lineage_id, ci=ci, target=target, status="pass",
                  **{key: summary[key] for key in ("plan_id", "validation_profile", "policy_version", "plan_scope")})
    results = root / "results"
    path = results / "groups.json"
    report = parse_evidence_json(path.read_bytes())
    expected = lanes(summary)
    require(report.items() >= dict(**common, schema="qaplet-m3-ci-groups.v1", scope="targeted-feedback",
                                   runner=runner, selected_groups=list(summary["groups"]),
                                   group_statuses=summary["groups"], failed_lanes=[], missing_lanes=[]).items()
            and report["formal_m3"] is False and report["lanes"].keys() == expected.keys(),
            "Incomplete or mismatched targeted groups")
    if summary["crypto"]:
        require("engine/startup" in expected, "Missing Crypto startup lane")
    replay = LaneReplay(root / "supply", sealed, report["provided_inputs"])
    receipts = {}
    for name, (group, lane) in expected.items():
        lane_path = results / name / "lane.json"
        row = report["lanes"][name]
        args = SimpleNamespace(output=lane_path.parent, lane=lane, target=target,
                               development_profile=summary["validation_profile"], policy_version=ci_profiles.VERSION,
                               plan_scope=summary["plan_scope"], plan_id=summary["plan_id"])
        observed = dict(group=group, lane=lane, exit_code=0)
        try:
            receipt = m3_groups.record_lane(args, group, observed, common.copy())
            require(receipt and common.items() <= receipt.items() and type(row["exit_code"]) is int
                    and observed.items() <= row.items(), "Incomplete or mismatched targeted lane " + name)
            host = receipt["host"]
            require((host["os"], host["execution_arch"]) == TARGETS[target] and host["runner_label"] == runner
                    and host["execution_mode"] == "native" and host["cpu"] == host["execution_arch"],
                    "Wrong targeted execution host")
            if summary["crypto"] and name == "engine/startup":
                check_crypto(receipt, lane_path.parent, summary["crypto"], root / "supply", sealed)
            replay.check(receipt, lane_path.parent)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
            raise ValueError(f"Invalid targeted evidence for {name}: {error}") from error
        receipts[name] = row["receipt"]["sha256"]
    require(re.fullmatch("[1-9][0-9]*", archive_id), "Missing targeted result archive")
    return dict(summary, lanes=receipts, report=identity(path)["sha256"], archive_id=archive_id,
                archive_sha256=digest(archive_digest.removeprefix("sha256:")))


def expected_provider(selection, offline):
    context = selection.get("run_context", {})
    run, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    if not offline:
        require(context.get("GITHUB_REPOSITORY") == os.environ["GITHUB_REPOSITORY"]
                and str(context.get("repository_id")) == os.environ["GITHUB_REPOSITORY_ID"],
                "Wrong live repository")
    require(context.get("GITHUB_RUN_ID") == run and context.get("GITHUB_RUN_ATTEMPT") == attempt
            and context.get("GITHUB_REPOSITORY")
            and all(type(context.get(k)) is int and context[k] > 0 for k in ("repository_id", "head_repository_id"))
            and context.get("head_branch"), "Mismatched targeted provider identity or attempt")
    head = selection["event_inputs"].get("pull_request", {}).get("head", {}).get("sha", selection["commit"])
    return dict(id=int(run), repository_id=context["repository_id"], head_repository_id=context["head_repository_id"],
                head_branch=context["head_branch"], head_sha=head)


def verify(jobs, selection, replay):
    import evidence_m3_native_provider as provider

    expected_run = expected_provider(selection, replay is not None)
    root = replay.parent if replay else Path("out")
    folders = list((root / "m3-summaries").iterdir())
    commit = selection["commit"]
    hosts = selection["m3_matrix"]["include"]
    expected = {row["target"]: binding(jobs, commit, **row) for row in hosts}
    require(expected and len(folders) == len(expected) == len(hosts), "Missing or duplicate targeted host")
    run, attempt = int(os.environ["GITHUB_RUN_ID"]), int(os.environ["GITHUB_RUN_ATTEMPT"])
    suffix = f"-{commit}-{attempt}"
    required = {name + suffix: number for name, number in inputs(jobs).items()}
    names = {*required, *(f"m3-targeted-{target}{suffix}" for target in expected), *(p.name for p in folders)}
    if replay:
        rows, _ = provider.catalogue_rows(identity(root / "artifacts.json"), root, unique_names=names)
    else:
        from ci_m3_replay import catalog
        context = dict(repository=os.environ["GITHUB_REPOSITORY"], run_id=run)
        output = root / "m3-gate"
        output.mkdir(parents=True, exist_ok=True)
        rows, _ = catalog(output, context, os.environ["GITHUB_TOKEN"], names)

    # For PRs the provider records the head, while the checkout and receipts
    # identify the tested merge. Both are bound by the recomputed plan.
    archives = {row["name"]: row for row in rows.values()}
    claimed = {name for name in archives if name.startswith("m3-summary-") and suffix + "-" in name}
    require(claimed == {p.name for p in folders}, "Missing or duplicate targeted summary")
    for name in names:
        row = archives.get(name)
        require(row and row["expired"] is False and provider.positive(row["size_in_bytes"])
                and all(type(row["workflow_run"].get(k)) is type(v) and row["workflow_run"][k] == v
                        for k, v in expected_run.items())
                and re.fullmatch("sha256:[a-f0-9]{64}", row["digest"])
                and (name not in required or str(row["id"]) == required[name]),
                "Missing or mismatched M3 archive " + name)
        provider.require_run_attempt(row, attempt, selection["event"])

    results = {}
    for folder in folders:
        path = folder / "summary.json"
        require(list(folder.iterdir()) == [path], "Missing or duplicate targeted summary file")
        summary = parse_evidence_json(path.read_bytes())
        target = summary["target"]
        require(target in expected and target not in results, "Unexpected or duplicate targeted host")
        require(folder.name == f"m3-summary-{target}{suffix}-{identity(path)['sha256']}",
                "Wrong targeted summary digest")
        original = archives[f"m3-targeted-{target}{suffix}"]
        receipts = summary["lanes"]
        require(receipts.keys() == lanes(expected[target]).keys()
                and len({digest(value) for value in receipts.values()}) == len(receipts)
                and summary == dict(expected[target], lanes=receipts, report=digest(summary["report"]),
                                    archive_id=str(original["id"]), archive_sha256=original["digest"][7:]),
                "Incomplete or mismatched targeted summary")
        results[target] = folder.name
    return results


if __name__ == "__main__":
    env = os.environ
    result = summarize(Path("out/m3-ci"), parse_evidence_json(env["CI_JOB_RESULTS"]), env["M3_TARGET"],
                       env["M3_RUNNER"], env["ARCHIVE_ID"], env["ARCHIVE_DIGEST"])
    output = Path("out/m3-summary/summary.json")
    write_json(output, result, exclusive=True)
    with Path(env["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        print("sha256=" + identity(output)["sha256"], file=stream)
