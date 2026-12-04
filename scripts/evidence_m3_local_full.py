# SPDX-License-Identifier: MIT
"""Bind and replay four local M3 Full workloads from an authenticated hosted supply."""
from node_oracle import require_native_host
from sdk_node_endurance import inspect_run, read_json, require, selected_file, values


TARGETS = {"Linux": "linux-x64", "Windows": "win-x64"}
WORKLOADS = {(target, mode) for target in TARGETS.values() for mode in ("mixed", "soak")}
IDENTITY_FIELDS = ("sha256", "size_bytes")


def same_bytes(actual, expected):
    return (type(actual["size_bytes"]) is int and type(expected["size_bytes"]) is int and
            values(actual, IDENTITY_FIELDS) == values(expected, IDENTITY_FIELDS))


def verify_local_full(runs, resolve, *, handoff, lineage, endurance_producer, endurance_driver):
    """Read selected originals using the caller's resolver and authenticated hosted identities."""
    require(isinstance(runs, list) and len(runs) == len(WORKLOADS),
            "Select four local Full originals for native Linux and Windows x64 mixed and OPEN workloads")

    def original_file(name):
        path = resolve(name)
        if not path.is_file():
            raise FileNotFoundError(f"Local Full original is missing or not a regular file: {path}")
        return path

    product = {key: handoff[key] for key in ("source", "recipe", "sdk")}
    cli, = handoff["primary_artifacts"]
    selected = {}
    for record in runs:
        path = selected_file(record, original_file)
        receipt = read_json(path)
        host = receipt["host"]
        target = TARGETS.get(host["os"])
        slot = (target, receipt["mode"])
        require(receipt["scope"] == "local" and type(receipt["requested"]) is int and
                slot in WORKLOADS and slot not in selected,
                "Select exactly one local Full original per native Linux and Windows x64 mixed and OPEN workload")
        require_native_host(host, target)
        for key, expected in product.items():
            require(receipt[key] == expected, f"Local Full workload differs from the selected product {key}: {path}")
        for key, expected, subject in (("handoff", lineage, "hosted Ubuntu lineage"),
                                       ("producer", endurance_producer, "authenticated Ubuntu endurance producer"),
                                       ("driver", endurance_driver, "frozen product endurance driver"),
                                       ("cli", cli, "hosted Ubuntu CLI")):
            require(same_bytes(receipt[key], expected), f"Local Full workload differs from the {subject}: {path}")
        selected[slot] = (path, record)

    producer = read_json(selected_file(endurance_producer, original_file))
    require(same_bytes(producer["handoff"], lineage),
            "Hosted endurance producer differs from the selected Ubuntu lineage")
    for key, expected in (("supplier", handoff["supplier"]), ("archive", handoff["archive"]), ("cli", cli)):
        require(same_bytes(producer[key], expected), f"Hosted endurance producer differs from the selected {key}")

    workloads = []
    for path, record in selected.values():
        workload = inspect_run(path, original_file, expected_source=product["source"],
                               expected_handoff=lineage["sha256"])
        require(same_bytes(workload["run"], record), f"Local Full original changed during replay: {path}")
        workloads.append(workload)
    return {"status": "pass", "scope": "local Linux and Windows Full workloads", **product,
            "lineage": lineage, "endurance_producer": endurance_producer, "endurance_driver": endurance_driver,
            "workloads": workloads}
