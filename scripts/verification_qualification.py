#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Join independent Guest, disconnected rebuild and Windows originals to the event plan."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from ci_full import require
from workflow_support import identity, parse_evidence_json, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]


def prepare_qemu(root, *, fetch=False, warm=False):
    """Read a pinned Ubuntu member independently of the guest transfer. Never install or execute it."""
    import io
    import subprocess
    import tarfile
    import tempfile
    from core_gate import same
    from evidence_m3_actual64k import QEMU_ID, QEMU_MEMBER
    from evidence_m3_native_provider import checked_identity
    from guest_inputs import qemu_archive

    installed = Path("/") / QEMU_MEMBER
    if not warm and installed.is_file() and same(identity(installed), QEMU_ID):
        return identity(installed)
    archive = qemu_archive(root, fetch=fetch)
    selected = root / ".cache/guests/tools" / installed.name
    require(selected.resolve() == selected and not selected.is_symlink(), "Aliased QEMU readback path")
    if not selected.exists():
        selected.parent.mkdir(parents=True, exist_ok=True)
        data = subprocess.check_output(["dpkg-deb", "--fsys-tarfile", archive], timeout=60)
        with tempfile.TemporaryDirectory(dir=selected.parent) as directory, tarfile.open(fileobj=io.BytesIO(data)) as package:
            member = package.getmember("./" + QEMU_MEMBER)
            require(member.isfile() and member.size == QEMU_ID["size_bytes"], "Unexpected QEMU package member")
            staged = Path(directory) / installed.name
            staged.write_bytes(package.extractfile(member).read())
            checked_identity(staged, QEMU_ID)
            staged.replace(selected)
    return checked_identity(selected, QEMU_ID)


def guest(plan, verify):
    import ci_m3_replay as replay
    from input_lock import InputLock
    from verification_plan import build_semantic_plan
    from ci_tiers import plan as original_plan

    token = os.environ.pop("GITHUB_TOKEN")
    event = Path(os.environ["GITHUB_EVENT_PATH"])
    name = os.environ["GITHUB_EVENT_NAME"]
    ref = os.environ["GITHUB_REF"]
    change = original_plan(argparse.Namespace(event_name=name, event_json=event, ref=ref, changed_paths=None,
                                              conservative_diff=True))
    payload = read_json(event)
    if name == "workflow_dispatch":
        change["delivery_intent"] = payload["inputs"]["delivery_intent"]
    require(build_semantic_plan(change) == plan and "guest_payload" in plan["artifacts"], "Wrong Guest plan")
    origin = plan["source"]
    output = ROOT / ("out/guest-readback" if verify else "out/m3-guest")
    output.mkdir(parents=True)
    context = dict(repository=origin["repository"], repository_id=int(os.environ["GITHUB_REPOSITORY_ID"]),
                   run_id=int(origin["run_id"]), attempt=int(origin["attempt"]), ref=ref, source_commit=origin["commit"])
    head = dict(ref=payload["pull_request"]["head"]["ref"] if name == "pull_request" else ref.split("/", 2)[-1],
                sha=origin["head"])
    if name in ("workflow_dispatch", "push"):
        context["dispatch_event" if name == "workflow_dispatch" else "push_event"] = replay.identity(event)
    names = replay.required_names(context, "targeted")
    if verify:
        names.append(f"m3-guest-{origin['commit']}-{origin['attempt']}")
    rows, _ = replay.catalog(output, context, token, names)
    originals = replay.download(output, replay.select(context, head, rows, names), token)
    transfer = originals.pop() if verify else None
    archive = ROOT / ".cache/downloads/cosmocc.zip"
    replay.provider.checked_identity(archive, InputLock().component("cosmocc")["archive"])
    binding = dict(scope="qualification", producer_manifest=os.environ["PRODUCER_MANIFEST"],
                   plan_id=plan["plan_id"], head=head, origin=origin,
                   provider={key: context[key] for key in replay.RUN_KEYS}, oracle_lock_uploaded=True,
                   workloads=plan["workloads"], target="linux-arm64", page_size=65536,
                   supplies=[dict(id=row["id"], name=row["name"], sha256=row["archive"]["sha256"],
                                  size_bytes=row["archive"]["size_bytes"]) for row in originals])
    require(len(binding["supplies"]) == 6, "Incomplete Guest supply")
    receipt = dict(timings_seconds={})
    replay.split_guests(output, receipt, binding, originals, archive, transfer)
    write_json(output / "receipt.json", receipt)


def linux_fixtures():
    """The original Linux cases, including CR without LF and deferred stream destruction."""
    from node_writable_acceptance import LIFECYCLE_CASES
    return {
        "node-readline/redirected.cjs": ("one\r\ntwo\rthree\nfour", [], '["one","two","three","four"]\n'),
        "node-writable/lifecycle.cjs": ("", ["async-destroy", "result.json"],
                                         json.dumps(LIFECYCLE_CASES["async-destroy"], separators=(",", ":"))),
        "node-fs/permissions.mjs": ("", [], "x"),
        "node-fs/metadata-permissions.mjs": ("", [], "kept"),
    }


def fixture_inputs():
    from node_oracle import LOCK
    node = read_json(LOCK)["targets"]["linux-x64"]
    return ["loaders/ape-x86_64.elf", "sdk/artifacts/qaplet.com", "oracle/cache/" + node["archive"]]


def compare_linux_fixtures(supply, plan):
    import platform
    import shutil
    import subprocess
    import tempfile
    from node_oracle import oracle_binary, LOCK
    from verification_lineage import ProducerManifest

    require((platform.system(), platform.machine()) == ("Linux", "x86_64"), "Native Linux x64 required")
    producer = ProducerManifest(supply / "manifest.json", plan["source"]["commit"], plan["plan_id"])
    inputs = [dict(identity(supply / name), path=name) for name in fixture_inputs()]
    producer.verify_inputs(inputs)
    runs = []
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp)
        loader, cli, archive = [Path(shutil.copyfile(supply / row["path"], root / Path(row["path"]).name))
                                for row in inputs]
        loader.chmod(0o755)
        cli.chmod(0o755)
        node, _, _ = oracle_binary(root, "linux-x64", read_json(LOCK))
        root.chmod(0o711)
        for fixture, (stdin, args, _) in linux_fixtures().items():
            script = Path(shutil.copyfile(ROOT / "tests/fixtures" / fixture, root / Path(fixture).name))
            script.chmod(0o644)
            for side, command in (("product", [loader, cli, "run", "--compat=node"]), ("oracle", [node])):
                case = root / (script.name + "-" + side)
                case.mkdir()
                if script.name == "permissions.mjs":
                    (case / "denied").write_bytes(b"secret")
                    (case / "denied").chmod(0)
                    (case / "readonly").mkdir(mode=0o555)
                if script.name == "metadata-permissions.mjs":
                    for name, contents, mode in (("permission-denied", b"private", 0),
                                                 ("permission-readonly", b"kept", 0o555)):
                        (case / name).mkdir()
                        (case / name / "file").write_bytes(contents)
                        (case / name).chmod(mode)
                (case / "stdin").write_bytes(stdin.encode())
                argv = [*command, script, *(["--"] if args and side == "product" else []), *args]
                launch = [] if os.getuid() == 65534 else ["sudo", "-n", "-u", "#65534", "-g", "#65534", "--"]
                case.chmod(0o733)
                with (case / "stdin").open("rb") as inp, (case / "stdout").open("wb") as out, (
                        case / "stderr").open("wb") as err:
                    result = subprocess.run([*launch, "/usr/bin/env", "-i", "PATH=", "HOME=" + str(case),
                        "/bin/sh", "-c", '/usr/bin/id -u >uid && exec "$@"', "fixture", *argv],
                        cwd=case, stdin=inp, stdout=out, stderr=err, timeout=30)
                sidecar = case / {"permissions.mjs": "mode.tmp", "metadata-permissions.mjs": "permission-readonly/file"}.get(
                    script.name, "result.json")
                # mode.tmp is 0640 and owned by the fixture UID. Keep that identity for readback.
                data = subprocess.check_output([*launch, "/bin/cat", "--", sidecar], timeout=5) if sidecar.exists() else None
                runs.append(dict(fixture=fixture, sha256=identity(script)["sha256"], side=side, args=args,
                                 uid=int((case / "uid").read_text()), exit_code=result.returncode,
                                 sidecar=data.decode() if data is not None else None,
                                 **{k: (case / k).read_bytes().decode() for k in ("stdin", "stdout", "stderr")}))
    report = dict(plan_id=plan["plan_id"], producer_manifest=producer.file_sha, inputs=inputs, runs=runs)
    verify_fixtures(report, plan, producer)
    return report


def verify_fixtures(report, plan, producer):
    producer.verify_inputs(report["inputs"])
    expected = [dict(fixture=name, sha256=identity(ROOT / "tests/fixtures" / name)["sha256"], side=side, args=args,
                     uid=65534, exit_code=0, stdin=stdin, stdout="", stderr="", sidecar=result)
                for name, (stdin, args, result) in linux_fixtures().items() for side in ("product", "oracle")]
    require(report["plan_id"] == plan["plan_id"] and report["producer_manifest"] == producer.file_sha
            and [row["path"] for row in report["inputs"]] == fixture_inputs() and report["runs"] == expected,
            "Linux stream or unprivileged filesystem result differs")


def check_fixtures(plan, root, jobs):
    from verification_lineage import ProducerManifest
    supply = ProducerManifest(root / "hosted/manifest.json", plan["source"]["commit"], plan["plan_id"])
    require(supply.file_sha == jobs["producer"]["outputs"]["manifest"], "Linux fixture supply differs")
    verify_fixtures(read_json(root / "results/linux-x64/_executions/linux-fixtures.json"), plan, supply)


def check_pages(plan, root, jobs):
    from sdk_guest import catalog
    native = read_json(root / "results/linux-arm64/_executions/runtime_startup.json")
    host = native["host"]
    require((host["os"], host["execution_arch"], host["execution_mode"]) == ("Linux", "aarch64", "native"),
            "Missing native ARM64 observation")
    page = host["page_size"]
    require(page in (4096, 65536), "Unknown native page size")
    if page == 65536:
        from verification_evidence import _check_page_variant
        return _check_page_variant(plan, root, jobs)
    report = read_json(root / "pages/sdk/import.json")
    expected = {case["case_id"] for case in catalog(65536)}
    require(report["status"] == "pass" and report["evidence_verified"] is True
            and report["qaplet_commit"] == plan["source"]["commit"] and report["plan_id"] == plan["plan_id"]
            and report["page_size"] == report["guest"]["page_size"] == 65536
            and report["guest"]["architecture"] == "aarch64" and report["execution_mode"] == "emulated-system"
            and len(report["cases"]) == len(expected) and set(report["required_cases"]) == expected
            and jobs["page-gaps"]["outputs"]["sdk_plan_id"] == plan["plan_id"], "Incomplete SDK guest")
    for probe in ("process", "tty", "stdio", "waker"):
        item = read_json(root / f"pages/m2/{probe}.json")
        require(item["status"] == "pass" and item["cases"] and all(c["status"] == "pass" for c in item["cases"]),
                "Guest probe failed " + probe)


def check_page_observations(raw):
    """Compare the deep probe's original NDJSON to the Core semantic contract."""
    import pages64k
    from core_gate import unique

    deep = {"pages64k." + name: 0 for name in pages64k.REQUIRED}
    deep.update({"pages64k.environment": 65536, "pages64k.unaligned-munmap-rejected": 22,
                 "pages64k.zero-map-rejected": 22, "pages64k.unaligned-map-rejected": -1,
                 "pages64k.unaligned-file-map-rejected": 22, "pages64k.zip-missing-rejected": 2})
    rows = unique([parse_evidence_json(line) for line in raw.splitlines()])
    require(rows.keys() == deep.keys() and all(
        row["status"] == "pass" and type(row["actual"]) is type(row["expected"]) is int
        and row["actual"] == row["expected"] == deep[key] for key, row in rows.items()),
        "Incomplete or incorrect 64 KiB observations")
    errno = rows["pages64k.unaligned-map-rejected"]["observed_errno"]
    require(type(errno) is int and errno in (1, 22), "Wrong unaligned map refusal")
    return sorted(deep)


def check_page_pipe(raw, case):
    import m2_stdio

    row = parse_evidence_json(raw)
    m2_stdio.collect({"cases": []}, [row], dict(case, timed_out=False), {"pipe.backpressure"}, {"os": "Linux"})
    pipe = row["actual"]
    require(pipe["filled"] >= 65536 and pipe["drained"] == pipe["write"] == 65536
            and pipe["requested"] == 131072 and pipe["errno"] == 11, "64 KiB pipe boundary differs")


def check_delta_outputs(commands, cases, evidence):
    """Replay the page-specific observations from the captured process bytes."""
    import m2_guest_cli_matrix as cli
    import pages64k
    import sdk_guest
    from arm64_guest import SDK_DEVELOPMENT_COMMAND_TIMEOUT
    from core_gate import unique

    signals = unique([row for row in cli.catalog() if row["kind"] == "signal" and row["mode"] in ("output", "help")])
    partial = unique(sdk_guest.catalog(65536))["qaplet-host.m2-process-js-partial"]
    from qualification_guest import delta_commands
    expected = unique(delta_commands())
    require(commands == expected and commands.keys() == cases.keys(), "Incomplete page delta commands")
    pages64k.check_probe_commands(commands, cases)
    require(commands[partial["case_id"]] == partial, "Wrong SDK partial-write assertion")
    for name, case in cases.items():
        command = commands[name]
        require(case["argv"] == command["argv"] and case["cwd"] == "/" and case["exit_code"] == 0
                and case["timeout_seconds"] == SDK_DEVELOPMENT_COMMAND_TIMEOUT
                and case["expected"] == {k: v for k, v in command.items() if k.startswith("expected_")}
                and not evidence.read(case["stderr_log"]), "Wrong page delta command: " + name)
        raw = evidence.read(case["stdout_log"])
        if name == "pages64k.suite":
            observations = check_page_observations(raw)
        elif name in signals:
            actual = cli.inspect_cli_capture(signals[name], raw)["actual"]
            require(actual["pipe_capacity_bytes"] == 65536 and actual["controller_child_reaped"] is True,
                    "Wrong CLI pipe size or missing child cleanup")
        elif name == partial["case_id"]:
            require(raw == partial["expected_stdout"].encode(), "Wrong runtime result: " + name)
        elif name == "m2-stdio.pipe.backpressure":
            check_page_pipe(raw, case)
        elif name.endswith(".facts") and (name.startswith("m2-") or name == "native-io.facts"):
            expected = dict(probe=name.removesuffix(".facts"), os="Linux", arch="aarch64", page_size=65536)
            if name == "m2-waker.facts":
                expected.update(helper_limit=1, symbolic_flags=dict(POLLIN=1, POLLOUT=4, POLLERR=8, POLLHUP=16, POLLNVAL=32))
            require(parse_evidence_json(raw) == dict(case_id="facts", status="pass", actual=expected),
                    "Wrong 64 KiB OS probe: " + name)
        elif name in ("qaplet-host.facts", "hello.facts", "quickjs-eval.facts"):
            require(parse_evidence_json(raw) == dict(probe=name.removesuffix(".facts"), arch="aarch64", page_size=65536),
                    "Wrong 64 KiB startup: " + name)
        else:
            require(parse_evidence_json(raw) == dict(probe="pages64k", arch="aarch64", page_size=65536),
                    "64 KiB loader or shell facts differ")
    return observations


def verify_page_delta(supply, cache, output, plan_id, **options):
    """Read back a single page-size experiment. Never issue a qualification verdict."""
    import stat
    from uuid import UUID
    from arm64_guest import cpio
    from core_gate import Evidence, unique, verify_guest_transport
    from qualification_guest import build_delta_manifest
    from sdk_guest import verify_64k_init

    supply, cache, output = (path.resolve() for path in (supply, cache, output))
    selected = build_delta_manifest(supply, cache, plan_id, **options)
    plan_id = selected["sdk_development_plan_id"]
    evidence = Evidence({}, output)
    ref = identity(output / "guest.json")
    item = evidence.report(ref, "arm64-guest")
    report_id = item["report_id"]
    producer_ci = read_json(supply / "sdk/build.json")["ci"] or {}
    require(all((item["ci"] or {}).get(k) == producer_ci.get(k) for k in ("commit", "run_id", "run_attempt")),
            "Guest execution differs from the SDK run or attempt")
    require(str(UUID(report_id)) == report_id and item["plan_id"] == plan_id
            and item["manifest"] == identity(output / "manifest.json")
            and evidence.json(item["manifest"]) == selected and item["files"] == selected["files"],
            "Wrong page delta plan or payload")
    qemu = item["qemu"]
    raw = output / "evidence" / report_id
    require(qemu["rootfs"] == identity(cache / "build" / report_id / "initramfs.cpio.gz")
            and qemu["init"] == identity(raw / "init") and qemu["protocol"]["log"] == identity(raw / "qemu-evidence.log")
            and qemu["serial_log"] == identity(raw / "qemu-serial.stdout.log")
            and qemu["stderr_log"] == identity(raw / "qemu-serial.stderr.log"), "Wrong page delta boot evidence")
    _, cases = verify_guest_transport(evidence, item, {}, sdk_64k=True, sdk_development=True)
    init = evidence.read(qemu["init"])
    token = "QAPLET_" + report_id.replace("-", "")
    verify_64k_init(init, selected, token)
    serial = evidence.read(qemu["serial_log"])
    require((token + " DONE ").encode() in serial and serial.rstrip().endswith(b"reboot: Power down"),
            "Truncated page delta serial console")
    lock = read_json(ROOT / "guests/arm64.lock.json")
    unpacked = cache / "unpacked" / lock["profiles"]["65536"]["id"]
    mode = stat.S_IFREG | 0o755
    files = {"init": (mode, init)}
    for entry in item["files"]:
        files[entry["guest_path"].lstrip("/")] = (mode, evidence.read(entry))
    if "base" in qemu:
        from evidence_m3_actual64k import checked_base
        expected = checked_base(cache, item) + cpio(files, section="overlay")
    else:
        for name, entry in lock["rootfs_files"].items():
            path = unpacked / entry["package"].removesuffix(".deb") / entry["path"]
            files[name] = (mode, evidence.read(dict(entry, path=str(path))))
        expected = cpio(files)
    require(expected == evidence.read(qemu["rootfs"]), "Page delta initramfs contents differ")
    deep = check_delta_outputs(unique(selected["commands"]), cases, evidence)
    return dict(scope="page_delta", status="pass", evidence_verified=True, release_ready=False,
                plan_id=plan_id, source=selected["source"], execution_mode="emulated-system", native_arm64_slot=False,
                page_size=item["guest"]["page_size"], report_id=report_id, guest_report=ref,
                manifest=item["manifest"], rootfs=qemu["rootfs"], commands=list(cases), observations=deep,
                **{k: selected[k] for k in ("producer_manifest", "workloads", "origin", "target", "scripts") if k in selected})


def check_guest(plan, root, jobs):
    raw = (root / "guest.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == jobs["guest-readback"]["outputs"]["digest"], "Guest digest differs")
    check_guest_records(plan, parse_evidence_json(raw), jobs["producer"]["outputs"]["manifest"])


def check_guest_records(plan, report, manifest):
    from ci_m3_replay import GUEST_SCOPES, SUPPLY_ROLES
    source = plan["source"]
    require(report["status"] == "pass"
            and report["scope"] == "qualification" and report["plan_id"] == plan["plan_id"]
            and report["producer_manifest"] == manifest
            and report["workloads"] == plan["workloads"] and report["origin"] == source
            and report["page_size"] == 65536 and report["target"] == "linux-arm64"
            and report["product"]["source"] == source["commit"], "Guest origin differs")
    expected = [f"{role}-{source['commit']}-{source['attempt']}" for role in SUPPLY_ROLES]
    require([row["name"] for row in report["supplies"]] == expected
            and len({row["id"] for row in report["supplies"]}) == len(expected), "Guest supply set differs")
    seen = set()
    for name, lanes in GUEST_SCOPES.items():
        section = report[name]
        require(set(section["lanes"]) == lanes and section["status"] == "pass"
                and section["evidence_verified"] is True and section["execution_mode"] == "emulated-system"
                and section["provider"] == report["provider"]["provider"], "Incomplete Guest replay " + name)
        seen.update(row["report_id"] for row in section["lanes"].values())
    require(len(seen) == 9, "Duplicate Guest execution")


def check_windows_offline(plan, root, jobs):
    import ci_network

    producer = jobs["producer"]["outputs"]
    offline = jobs["windows-offline-trial"]
    require("windows_trial" in plan["artifacts"] and "win-x64" in plan["targets"]
            and offline["result"] == "success", "Missing Windows offline execution")
    path = root / "windows/offline.json"
    require(identity(path)["sha256"] == offline["outputs"]["digest"], "Windows offline digest differs")
    supplied = ci_network.check_offline_supply(producer["offline"])
    require(supplied["profile"] == ("combined" if "evidence_bundle" in plan["artifacts"] else "network"),
            "Windows offline profile differs")
    actual = ci_network.replay_offline(path.parent, plan["source"], plan["plan_id"],
                                       producer["manifest"], producer["offline"])
    require(read_json(path) == actual, "Windows offline summary contradicts originals")
    return supplied["files"]


def check_windows(plan, root, jobs):
    import ci_network
    offline = check_windows_offline(plan, root, jobs)
    digest = jobs["producer"]["outputs"]["network"]
    require(ci_network.check_supply(digest) == digest, "Windows trial supplier differs")
    files = read_json(ci_network.KIT / "manifest.json")["files"]
    require(all(files["combined/" + k] == offline[k] for k in ("qaplet-one.com",
                *(app + ext for app in ci_network.APPS for ext in (".com", ".qjb")))), "Windows combined inputs differ")
    for host, folder in (("linux-x64", "hosted"), ("win-x64", "windows")):
        differential = read_json(root / "results" / host / "_executions/network_loopback.json")
        ci_network.check_receipt(host, digest, read_json(root / folder / "receipt.json"), differential=differential)
    check_windows_diagnostics(plan, root)


def check_windows_diagnostics(plan, root):
    from ci_identity import validate_ci_identity
    from core_gate import same, unique
    from verification_lineage import ProducerManifest

    def execution(target, name):
        directory = root / "results" / target
        receipt = read_json(directory / f"{target}-{name}.json")
        raw = directory / "_executions" / (name + ".json")
        require(identity(raw)["sha256"] == receipt["artifact_lineage"]["raw_report"]["sha256"],
                "Changed Windows CLI prerequisite " + name)
        return read_json(raw)

    source = plan["source"]
    files = ProducerManifest(root / "hosted/manifest.json", source["commit"], plan["plan_id"]).files
    linux = execution("linux-x64", "sdk_cli_consumer")
    windows = execution("win-x64", "sdk_public_abi")
    require(linux["scope"] == "cli-consume" and linux["status"] == "pass"
            and same(linux["consumer_report"], files["cli-contract/build.json"]), "CLI build differs from Ubuntu producer")
    for scope in ("run", "windows-cli-diagnostics"):
        report = read_json(root / f"windows/{scope}.json")
        ci, host = report["ci"], report["host"]
        validate_ci_identity(ci)
        require((report["schema_version"], report["report_kind"], report["scope"], report["status"]) ==
                (1, "qaplet-sdk-cli", scope, "pass") and ci == windows["ci"] and host == windows["host"]
                and (ci["commit"], ci["run_id"], ci["run_attempt"], ci["runner_os"], ci["runner_arch"]) ==
                (source["commit"], source["run_id"], source["attempt"], "Windows", "X64")
                and (host["os"], host["cpu"], host["execution_arch"], host["execution_mode"]) ==
                ("Windows", "x86_64", "x86_64", "native")
                and report["loader"] == {"status": "not_applicable", "route": "Windows PE CreateProcess"}
                and report["sdk_recipe"]["git_commit"] == source["commit"]
                and all(report[k] == linux[k] for k in ("sdk", "sdk_recipe"))
                and same(report["consumer_report"], linux["consumer_report"])
                and same(report["producer_report"], files["sdk/build.json"])
                and same(report["cli_artifact"], files["sdk/artifacts/qaplet.com"]), "Windows CLI execution identity differs")
        check_windows_cli_cases(root / "windows", report, files, unique(linux["cases"]))


def windows_cli_inventory(report):
    from core_gate import unique
    from m2_native_matrix import preview_additions
    cases = unique(report["cases"])
    if report["scope"] == "run":
        expected = set(read_json(ROOT / "scripts/m2_native_catalog.json")["platforms"]["Windows"]["cli"])
        expected.update(preview_additions(True))
    elif report["scope"] == "windows-cli-diagnostics":
        expected = {"qaplet-cli." + name for name in ("node-null-stdin-write-only", "node-null-stdin-readable",
                    "node-null-stdin-eof", "node-implicit-drive", "relay-egress-ready-held-distinct",
                    "relay-egress-ready-held-aliased", "relay-egress-relay-released-after-cutoff",
                    "relay-egress-multichunk-deadline", "relay-egress-writer-return-held")}
    else:
        raise ValueError("Unknown Windows CLI scope")
    require(cases.keys() == expected and report["commands"] and
            report["commands"] == [cmd for row in cases.values() for cmd in row.get("commands", [])],
            "Incomplete Windows CLI cases or commands")
    return cases


def windows_cli_arguments(base, cli, host, modules):
    from sdk import producer_cli_cases
    from sdk_cli import check_windows_null_stdin, digest, dual_channel_source

    args = {name: [cli, *(s.replace("{modules}", str(modules)) for s in argv)]
            for name, argv, *_ in producer_cli_cases()}
    args["sdk-results"] = [host, "--m2-cli-results"]
    for name in ("process-dual-channel", "process-read-backpressure"):
        source = dual_channel_source([str(host), "--m2-cli-emit"], name.endswith("backpressure"))
        args[name] = [cli, "eval", "--source", source]
    extra = {}

    def expect(name, argv, code, out, err=b""):
        args[name] = argv
        extra["qaplet-cli." + name] = dict(expected=dict(exit_code=code, stdout=digest(out),
                                                        stderr=digest(err), stderr_contains=False))

    check_windows_null_stdin(None, None, None, cli, modules, emit=lambda *a, **kw: expect(*a[3:]))
    entry = base / "node-implicit-drive/entry.mjs"
    expect("node-implicit-drive", [cli, "run", "--compat=node", entry.name], 0,
           "\n".join(map(str, (entry.parent, entry, entry, cli))).encode())
    expect("synchronous-pipes-unsupported", [cli, "eval", "--source",
           "import('qaplet:stdio').then(s=>s.stdin===null&&s.stdout===null&&s.stderr===null)"], 0, b"true\n")
    return args, extra


def check_relay_egress(name, row, originals, help_bytes):
    from input_lock import canonical

    cmd, = row["commands"]
    originals.command(cmd, expected=1)
    stdout, stderr = (originals.read(cmd[k + "_log"]) for k in ("stdout", "stderr"))
    events = [parse_evidence_json(line) for line in originals.read(row["trace"]).splitlines()]
    ops = [e["operation"] for e in events]
    waits = [e["value"] for e in events if e["operation"] == "relay-native-bounded-wait"]
    ready = name.startswith("relay-egress-ready-held-")
    cutoff = name.endswith("released-after-cutoff")
    alias = cutoff or name.endswith(("aliased", "writer-return-held"))
    size = row["stdout_prefilled_bytes"]
    require(row["controlled_system_fixture"] is True and row["stderr_is_duplicate_of_stdout"] is alias
            and type(size) is int and (0 < size <= 65536 if ready or cutoff else size == 0)
            and canonical(events) == canonical(row["observations"]) and waits
            and all(type(w) is int and 0 < w <= 5000 for w in waits), "Relay egress trace differs")
    release = ("first-writer-joined", "first-writer-native-handle-closed", "first-writer-ready-closed",
               "first-writer-completion-closed", "first-writer-record-freed")
    retire = ("relay-joined", "relay-native-handle-closed")
    require(all(ops.count(op) <= 1 for op in (*release, *retire, "relay-return-released")),
            "Repeated writer or relay retirement")
    if ready or cutoff:
        require(stdout == b"X" * size, "Wrong prefilled pipe")
    if cutoff:
        order = ("first-writer-delivery-timeout", "relay-return-released", *release, *retire)
        require(all(op in ops for op in order) and [ops.index(op) for op in order] ==
                sorted(ops.index(op) for op in order), "Relay or writer released out of order")
        tail = events[ops.index(retire[-1]) + 1:]
        waits = [e["value"] for e in tail if e["operation"] == "writer-output-wait"]
        require(waits and all(type(w) is int and 0 <= w <= 250 for w in waits)
                and any(e["operation"] == "stderr-write-entered" for e in tail), "Missing bounded diagnostic")
        return
    require(not set(retire).intersection(ops), "Held relay claimed retirement")
    if name.endswith("multichunk-deadline"):
        chunks = [e["value"] for e in events if e["operation"] == "stdout-write-entered"]
        delivery = [e["value"] for e in events[:ops.index("relay-native-zero-check")] if e["operation"] == "writer-output-wait"]
        require(delivery and all(type(w) is int and 0 <= w <= 250 for w in delivery)
                and 1 <= len(chunks) <= 2 and all(type(n) is int and n > 0 for n in chunks)
                and len(stdout) == sum(chunks) and stdout.startswith(b'{"')
                and b"interrupt relay retained" in stderr, "Relay deadline differs")
        return
    require(not set(release).intersection(ops), "Held writer claimed retirement")
    incomplete = b"Host output native cleanup incomplete"
    if ready:
        require("first-writer-ready-held" in ops and "stdout-write-entered" not in ops
                and (ops.count("writer-entered") == 1 if alias else
                     b"interrupt relay retained" in stderr and incomplete in stderr), "Writer readiness differs")
    else:
        require("first-writer-return-held" in ops and stdout.startswith(help_bytes) and incomplete in stdout,
                "Writer return differs")


def check_windows_cli_cases(directory, report, files, linux):
    from pathlib import PureWindowsPath as Win
    from core_gate import Evidence, same, unique, interval
    from m2_native_matrix import check_relay_trace, validate_cli
    import sdk

    cli = Win(report["cli_artifact"]["path"])
    require(cli.is_absolute() and cli.parts[-3:] == ("sdk", "artifacts", "qaplet.com"), "Invalid Windows CLI path")
    fixtures = cli.parents[2] / "cli-contract/artifacts"
    host, modules = fixtures / "qaplet-cli-host.com", cli.parent / "sdk/modules"
    required = {str(fixtures / suffix): files["cli-contract/artifacts/" + suffix]
                for suffix in ("qaplet-cli-host.com", "qaplet-cli-output-observer.com",
                               "qaplet-cli-relay-retirement.com", "qaplet-cli-posix-relay.com")}
    supplied = unique(report["artifacts"], "path")
    require(supplied.keys() == required.keys() and all(same(supplied[k], v) for k, v in required.items()),
            "Windows CLI fixtures differ from supply")
    cases = windows_cli_inventory(report)
    base = Win(report["commands"][0]["cwd"]).parent
    require(base.is_absolute() and base.parent.name == "evidence" and ".." not in base.parts,
            "Invalid Windows CLI evidence directory")
    originals = Evidence({"path_mappings": [{"source": str(base), "root": "evidence/" + base.name}]}, directory)
    args, extra = windows_cli_arguments(base, cli, host, modules)
    begin, end = interval(report)
    ordinary, contracts = [], []
    for key, row in cases.items():
        name = key.removeprefix("qaplet-cli.")
        work = base / name
        terminal, native = name.startswith("terminal-"), name.startswith("overlapped-")
        require(row["required"] is True and row["status"] == "pass" and "command" not in row, "Incomplete " + key)
        require(("terminal_readback" in row) == terminal and ("native_record" in row) == native, key)
        if native:
            cmd = row["actual"]
            observer = not name.startswith("overlapped-normal-")
            artifact = supplied[str(fixtures / "qaplet-cli-output-observer.com")] if observer else report["cli_artifact"]
            require("commands" not in row and row["artifact"] == artifact and len(cmd["argv"]) == 4
                    and cmd["argv"][0] == artifact["path"] and bool(cmd["argv"][3])
                    and cmd["mode"] == ("diagnostic" if name.endswith("diagnostic") else "value")
                    and cmd["fault_injected"] is name.endswith("unknown-completion")
                    and cmd["argv"][1:3] == ["eval", "--source"] and row["controlled_system_fixture"] is observer
                    and row["native_record"]["path"] == str(work / "result.json")
                    and begin.timestamp() <= cmd["started_unix"] <= cmd["finished_unix"] <= end.timestamp(), key)
            if cmd["events"]:
                require([parse_evidence_json(line) for line in originals.read(work / "host-output-native.ndjson").splitlines()]
                        == cmd["events"], "Changed OVERLAPPED trace")
        else:
            cmd, = row["commands"]
            start, finish = interval(cmd)
            require(begin <= start <= finish <= end and cmd["timed_out"] is False, key)
        prefix = "conpty." if terminal else ""
        require(cmd["cwd"] == str(work) and all(cmd[k + "_log"] == str(work / (prefix + k + ".log"))
                for k in ("stdout", "stderr")), "Windows CLI log or cwd differs for " + key)
        if name.startswith("relay-"):
            relay = fixtures / "qaplet-cli-relay-retirement.com"
            argv = ["capabilities", "--json"] if name.endswith("multichunk-deadline") else ["--help"]
            released = name == "relay-retirement-released"
            require(cmd["argv"] == [str(relay), *argv] and cmd["exit_code"] == int(not released)
                    and row["native_cleanup_complete"] is released and row["trace"]["path"] == str(work / "relay-retirement.ndjson")
                    and row["observations"], "Windows relay differs")
            help_bytes = next(out.encode() for label, _, _, out, _ in sdk.CLI_CASES if label == "help")
            if name.startswith("relay-retirement-"):
                check_relay_trace(report, row, originals, help_bytes, str(relay))
            else:
                check_relay_egress(name, row, originals, help_bytes)
            continue
        if terminal:
            args[name] = [host, "--m2-cli-terminal", cli, host, "-", modules / "cli-terminal.mjs", name.removeprefix("terminal-")]
            require(row["native_cleanup_complete"] is True and row["terminal_readback"]["path"] == str(work / "cli-terminal.ndjson")
                    and row["startup_observations"]["path"] == str(work / "cli-startup.ndjson")
                    and row["child_status"] == originals.json(work / "cli-child-status.json")
                    and row["startup_codepages"] == originals.json(work / "cli-startup-codepages.json")
                    and not cmd["error"] and cmd["cleanup"] and all(cmd["cleanup"].values()), "Windows terminal readback differs")
            if name.endswith("unicode"):
                require(row["codepage"] == originals.json(work / "cli-codepage.json"), "Windows codepage differs")
        if not native:
            if name not in args:
                # Shared literal eval arguments follow the Linux loader and CLI.
                args[name] = [cli, *linux[key]["commands"][0]["argv"][2:]]
            require(cmd["argv"] == list(map(str, args[name])), "Windows CLI argv differs for " + key)
        if not terminal and not native:
            if name.startswith("node-null-stdin-"):
                require(row["stdin"] is None and row["native"]["access"] == ("wb" if name.endswith("write-only") else "rb"), key)
            else:
                require(row["stdin"]["path"] == str(work / "stdin.bin") and row["native_cleanup_complete"] is True, key)
            if name == "node-implicit-drive":
                require(row["native"]["entry"]["path"] == str(work / "entry.mjs") and row["native"]["COSMOSDRIVE"] == work.drive, key)
                originals.read(row["native"]["entry"])
        ordinary.append(row)
        contract = {} if terminal or native else {"expected": (extra.get(key) or linux[key])["expected"]}
        contracts.append(dict(contract, case_id=key))
    # The matrix reader replays raw byte expectations, ConPTY restoration and OVERLAPPED ownership.
    validate_cli(dict(cases=ordinary, host=report["host"]), dict(cases=contracts), originals)


def check_core(plan, root, jobs):
    data = read_json(root / "core.json")["core"]
    require(data["status"] == "pass" and len(data["coverage"]) == 6
            and data["offline"]["status"] == "pass" and len(data["offline"]["cases"]) == 16,
            "Missing full Core, page or disconnected rebuild evidence")
    for producer in data["producers"].values():
        ci = producer["ci"]
        require((ci["run_id"], ci["run_attempt"], ci["commit"]) ==
                tuple(plan["source"][key] for key in ("run_id", "attempt", "commit")), "Wrong Core origin")
    return data


def supplements():
    from verification_catalog import load_policies
    policies = load_policies()
    rows = policies["qualification_readbacks"]
    readers = {fn.__name__: fn for fn in (check_core, check_pages, check_guest, check_windows, check_fixtures)}
    require(len(rows) == len(readers) and {item["reader"] for item in rows.values()} == set(readers)
            and all(item["jobs"] and item["target"] in policies["qualification_targets"] for item in rows.values()),
            "Incomplete qualification readback catalog")
    return [(cid, item["target"], item["jobs"], readers[item["reader"]]) for cid, item in rows.items()]


def readback(plan, root, jobs):
    for cid, target, prerequisites, verify in supplements():
        try:
            for job in prerequisites:
                require(jobs[job]["result"] == "success", job + " did not pass")
            verify(plan, root, jobs)
            yield cid, target, ""
        except (KeyError, TypeError, ValueError, OSError, AttributeError) as error:
            yield cid, target, str(error)


if __name__ == "__main__":
    from build_ape import BuildError
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_subparsers(dest="phase", required=True)
    tool = phases.add_parser("prepare-qemu")
    tool.add_argument("--fetch", action="store_true", help="Allow fetching the pinned original Ubuntu package")
    tool.add_argument("--warm", action="store_true", help="Check the archive even when the installed member matches")
    for phase in ("guest", "verify"):
        phases.add_parser(phase).add_argument("--plan", type=Path, required=True)
    fixtures = phases.add_parser("linux-fixtures")
    for name in ("supply", "plan", "output"):
        fixtures.add_argument("--" + name, type=Path, required=True)
    delta = phases.add_parser("verify-page-delta")
    for name in ("supply", "cache", "output"):
        delta.add_argument("--" + name, type=Path, required=True)
    choice = delta.add_mutually_exclusive_group(required=True)
    choice.add_argument("--plan-id")
    choice.add_argument("--plan", type=Path)
    delta.add_argument("--producer-manifest")
    args = parser.parse_args()
    if args.phase == "prepare-qemu":
        print(json.dumps(prepare_qemu(ROOT, fetch=args.fetch, warm=args.warm)))
    elif args.phase == "linux-fixtures":
        write_json(args.output, compare_linux_fixtures(args.supply, read_json(args.plan)), exclusive=True)
    elif args.phase == "verify-page-delta":
        try:
            print(json.dumps(verify_page_delta(args.supply, args.cache, args.output, args.plan_id,
                                              plan=args.plan, producer_manifest=args.producer_manifest)))
        except (BuildError, OSError, KeyError, TypeError, ValueError, AttributeError) as error:
            parser.exit(1, f"64 KiB page delta rejected: {error}\n")
    else:
        guest(read_json(args.plan), args.phase == "verify")
