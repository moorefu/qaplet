#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build public C clients with the SDK producer and replay them on canonical Linux."""

import argparse
from pathlib import Path
from types import SimpleNamespace

from build_ape import BuildError
from foundation import host_facts
from input_lock import consume_identity
from m3_native_matrix import Originals, recorded_path
import m3_exit_finish_c
import m3_format_c
import m3_json_c
from sdk_node_mixed import require_identity
from startup import check_ci_commit, ci_facts, measured_host, select_loader
from workflow_support import identity, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = {"sdk.public_c_module_format": m3_format_c, "sdk.public_c_json": m3_json_c,
           "runtime.public_c_exit_finish": m3_exit_finish_c}
HANDOFF = "public-c-supply.json"


def supplier(supply, commit):
    sdk = read_json(supply / "sdk/build.json")
    recipe = sdk["sdk_recipe"]
    if (sdk["status"] != "pass" or sdk["host"]["os"] != "Linux" or not commit
            or recipe["git_commit"] != commit or recipe["working_tree_dirty"] is not False):
        raise ValueError("Expected the exact clean Ubuntu SDK producer")
    consume_identity(sdk, {})
    ci = ci_facts()
    check_ci_commit(sdk, {"ci": ci})
    if ci and sdk["ci"]["run_id"] != ci["run_id"]:
        raise ValueError("SDK belongs to another workflow run")
    return sdk


def build(plan, supply):
    commit = plan["source"]["commit"]
    sdk = supplier(supply, commit)
    handoff = dict(source=commit, workspace=str(ROOT), recipe=sdk["sdk_recipe"]["sha256"],
                   sdk=sdk["sdk"]["sha256"], supplier=identity(supply / "sdk/build.json"),
                   archive=require_identity(supply / "sdk/artifacts/qaplet-sdk.zip", sdk["package"]),
                   replay={})
    write_json(supply / HANDOFF, handoff)
    selected = [item["id"] for item in plan["contracts"] if item["id"] in CLIENTS]
    for contract_id in selected:
        client = CLIENTS[contract_id]
        if client.build(SimpleNamespace(supply=supply), sdk, identity(supply / HANDOFF), handoff):
            raise ValueError("Public consumer build failed for " + contract_id)
        if read_json(supply / client.SPEC.receipt)["status"] != "pass":
            raise ValueError("Incomplete build for " + contract_id)


def run(args, supply):
    client = CLIENTS[args.contract]
    output = args.report.with_suffix("").resolve()
    output.mkdir(parents=True)
    # This is the original replay driver's native report. The runner owns
    # the separate semantic receipt and binds it to these exact bytes.
    raw = dict(schema="qaplet-m3-ci-lane.v1", formal_m3=False, scope=client.SCOPE, status="fail",
               target="linux-x64", host=host_facts(), ci=ci_facts(), commands=[], invocations=[],
               workspace=str(ROOT))
    try:
        sdk = supplier(supply, args.source_commit)
        handoff = read_json(supply / HANDOFF)
        require_identity(supply / "sdk/build.json", handoff["supplier"])
        require_identity(supply / "sdk/artifacts/qaplet-sdk.zip", handoff["archive"])
        raw.update(source=args.source_commit, recipe=sdk["sdk_recipe"]["sha256"],
                   sdk=sdk["sdk"]["sha256"], lineage=identity(supply / HANDOFF))
        options = SimpleNamespace(expected_os="Linux", expected_arch="x86_64", runner_label=args.runner_label,
                                  timeout=30, loader_dir=supply / "loaders", loader_manifest=None)
        measured_host(options, raw, output)
        loader = select_loader(options, raw)
        original = recorded_path(handoff["supplier"]["path"]).parent.parent
        originals = Originals([str(original) + "=" + supply.as_posix()])
        client.run(output, supply, loader, raw, handoff, originals)
    except (BuildError, KeyError, ValueError, TypeError, OSError) as error:
        raw.update(status="fail", reason=str(error))
    finally:
        write_json(args.report, raw)
    return int(raw["status"] != "pass")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--supply", type=Path, required=True)
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser("build").add_argument("--plan", type=Path, required=True)
    consumer = commands.add_parser("run")
    consumer.add_argument("--contract", choices=CLIENTS, required=True)
    consumer.add_argument("--source-commit", required=True)
    consumer.add_argument("--runner-label", required=True)
    consumer.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.operation == "build":
        build(read_json(args.plan), args.supply.resolve())
        return 0
    return run(args, args.supply.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
