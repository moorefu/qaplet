#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Read back an independently selected Ubuntu SDK supply for v0.1.0-alpha.1 offline.

Only checks supply integrity and declared versions. Never runs supplied code or
issues a preview, release, provider authenticity or historical M2 decision.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import stat
import struct
from types import SimpleNamespace
import zipfile
import zlib

import ape_helpers
import dev_execution
import evidence_store
from evidence_m3_native_provider import checked_identity, require, selected_file
import input_lock
import m2_process_pe
import native_toolchain
from nightly_toolchain import safe_link_target
import quickjs_source
import sdk
from workflow_support import identity, parse_evidence_json

ROOT = Path(__file__).resolve().parents[1]
TARGET = "0.1.0-alpha.1"
# Independent Ubuntu compiler .d files, including the locked input_id. Reproduction and
# original identities are recorded in .scratch/qaplet-s2-alpha/issues/01-offline-sdk-supply.md.
HELPER_DEPENDENCIES_SHA256 = "a1a05ecd93e4cd0f5b29761ab9032f67d2df75c34c180001828bc2f4d0982245"
# Producer order and work directories in sdk.build.
PRODUCTS = {"qaplet-host": "", "qaplet": "cli", "qaplet-example": "example", "qaplet-m2-example": "m2-example"}


def read_producer(args):
    input_lock.exact_hash(args.source_commit, 40)
    input_lock.exact_hash(args.build_sha256)
    path = selected_file(args.build_report, Path.cwd())
    raw = path.read_bytes()
    require(input_lock.sha(raw) == args.build_sha256, "Build report SHA-256 differs from selection")
    producer = parse_evidence_json(raw)
    require(isinstance(producer, dict) and producer.get("report_kind") == "qaplet-sdk"
            and type(producer.get("schema_version")) is int and producer["schema_version"] == 1
            and producer.get("scope") == "build" and producer.get("status") == "pass"
            and producer.get("controlled_probe") is False and producer["host"]["os"] == "Linux",
            "Expected a successful ordinary Ubuntu SDK producer")
    commands = producer["commands"]
    require(isinstance(commands, list) and commands and all(
        record["timed_out"] is False and type(record["exit_code"]) is int and record["exit_code"] == 0
        for record in commands), "Missing, failed or interrupted build command")
    ci = producer["ci"]
    require(producer["sdk_recipe"]["git_commit"] == args.source_commit
            and (ci is None or ci["commit"] == args.source_commit), "Product commit differs from selection")
    return producer


class ArchiveMember(zipfile.Path):
    """Let the native tool verifier stream original bytes without extracting or running them."""

    def stat(self):
        return SimpleNamespace(st_size=self.root.getinfo(self.at).file_size)

    def __fspath__(self):
        # plan_view uses the archive root only for PurePosixPath containment/relative_to.
        return "/" + self.at

    def resolve(self, *, strict):
        # The locked ZIP has only direct relative links to files. Never follow a host path.
        target = self.read_bytes().decode("utf-8")
        require(strict and safe_link_target(target), "Unsafe toolchain link")
        name = posixpath.normpath(posixpath.join(posixpath.dirname(self.at), target))
        require(".." not in PurePosixPath(name).parts and stat.S_ISREG(self.root.getinfo(name).external_attr >> 16),
                "Unproven toolchain link target: " + name)
        return PurePosixPath("/") / name


def check_native_helpers(original, toolchain, native):
    with zipfile.ZipFile(original) as archive:
        _, identities, plan = native_toolchain.plan_view(ArchiveMember(archive), toolchain)
    helpers = list(identities.values())
    # The producer uses json.dumps with default separators, unlike sdk.digest.
    require(native["helpers"] == helpers
            and native["helper_set_sha256"] == input_lock.sha(json.dumps(helpers, sort_keys=True).encode())
            and native["layout_sha256"] == input_lock.sha(json.dumps(plan, sort_keys=True).encode()),
            "Native helper set or layout differs from original toolchain ZIP")
    return [(index, item["path"]) for index, item in enumerate(plan) if item["kind"] == "native-executable"]


def check_helper_dependencies(portable, original, locked, base):
    # ape_helpers.prepare records resolved depfile inputs. The packer consumes the patched unit.
    patch = portable["source"]["patches"][0]
    patched = portable["patched_source"]
    patched_path = str(PurePosixPath(portable["build_directory"]) / "source" / patch["source"])
    require(patched["path"] == patched_path and patched["sha256"] == patch["result_sha256"],
            "Portable helper patch output mismatch")
    expected = {str(base / row["path"]): ("ape/" + row["path"], row)
                for row in locked.component("ape_helpers")["files"] if row["path"] != patch["source"]}
    expected[patched_path] = ("patched/" + patch["source"], patched)
    for row in locked.component("cosmocc")["files"]:
        if row["kind"] == "file" and row["path"].startswith("include/"):
            expected[original + "/" + row["path"]] = ("cosmocc/" + row["path"], row)

    # Preserve the producer's first occurrence order across sorted depfiles. A subset of
    # allowed headers, or a substitute of the same length, does not prove the recipe.
    dependencies = []
    for row in portable["effective_headers"]:
        path = row["path"]
        require(path in expected, "Unexpected or duplicate helper input: " + path)
        logical, bound = expected.pop(path)
        require(input_lock.same_content(row, bound), "Changed helper dependency: " + path)
        dependencies.append(dict(row, path=logical))
    digest = sdk.digest(dict(input_id=locked.identity()["input_id"], dependencies=dependencies))
    require(digest == HELPER_DEPENDENCIES_SHA256, "Unproven portable helper dependency inventory")
    return {"count": len(dependencies), "sha256": digest, "basis": "locked-recipe-depfiles"}


def direct_sdk_target(producer, argv):
    # M0 runs portable-build and also calls M3. Both jobs record the caller's workflow.
    portable = "out/sdk"
    m3 = "out/m3-ci/supply/sdk"
    caller = "M0 Fast / Cross / Full (locked inputs)"
    for target in (portable, m3):
        if argv == ["scripts/sdk.py", "build", "--output-dir", target + "/artifacts",
                    "--report", target + "/build.json"]:
            break
    else:
        raise ValueError("Unproven direct SDK invocation")

    ci = producer["ci"]
    if ci is None:
        require(target == portable, "M3 SDK invocation requires CI identity")
        return target
    fields = {"run_id", "run_attempt", "workflow", "commit", "runner_name", "runner_os",
              "runner_arch", "image_os", "image_version"}
    require(isinstance(ci, dict) and ci.keys() == fields
            and all(isinstance(v, str) and v.isprintable() and v == v.strip() and v for v in ci.values())
            and all(re.fullmatch(r"[1-9][0-9]*", ci[key]) for key in ("run_id", "run_attempt"))
            and (ci["workflow"] in (caller, "Qaplet CI") or (target == m3 and ci["workflow"] in
                ("M3 acceptance evidence", "Runtime verification and manual endurance")))
            and ci["commit"] == producer["sdk_recipe"]["git_commit"]
            and ci["runner_os"] == "Linux" and ci["runner_arch"] == "X64"
            and ci["image_os"] == "ubuntu24",
            "Incomplete or inconsistent SDK invocation identity")
    return target


def check_invocation(producer, checkout, locked):
    """Accept only the default Fast, portable-build, M3 or frozen SDK producer invocation."""
    call = producer["build_input_snapshot"].get("invocation")
    require(isinstance(call, dict) and isinstance(call.get("argv"), list) and call["argv"],
            "Missing SDK invocation")
    root = PurePosixPath(checkout)
    cache = root / ".cache"
    entry = call["argv"][0]
    fast = entry == "scripts/local_check.py"
    if fast:
        script = "scripts/local_check.py"
        argv = [script, "--profile", "all", "--output-dir", "out/fast", "--report", "out/fast/check.json"]
        target = cache / "build/local-check" / producer["sdk_recipe"]["sha256"]
        build_dir = target / "objects"
    else:
        script = "scripts/sdk.py"
        if entry == script:
            argv = call["argv"]
            target = root / direct_sdk_target(producer, argv)
        else:
            # dev_execution.frozen_sdk runs from the snapshot but shares its workspace cache.
            require(root.name == "source" and entry == str(root / script), "Unproven SDK invocation")
            target = root.parent
            cache = PurePosixPath(producer["native_toolchain"]["original_tree"]).parents[3]
            argv = dev_execution.sdk_command(root, cache, target)[2:]
        build_dir = cache / "build/sdk"
    run_id = producer["report_id"]
    output = target / "artifacts"
    evidence = target / "evidence" / run_id
    expected = identity(ROOT / script)
    signature = {"original": dict(expected, path=str(root / script)),
                 "retained": dict(expected, path=str(evidence / "consumer-entrypoint.py"))}
    require(call == {"argv": argv, "cwd": checkout, "entrypoint": signature},
            "SDK invocation differs from default producer or checkout")
    # local_check.sdk_report omits evidence_directory. sdk.main always emits it.
    directory = producer.get("evidence_directory", str(evidence) if fast else None)
    source = quickjs_source.cache_path(SimpleNamespace(cache=cache / "quickjs"), locked.component("quickjs"))
    helper = cache / "sources/ape-loader" / locked.component("ape_helpers")["commit"]
    require(root.is_absolute() and cache.is_absolute() and ".." not in root.parts + cache.parts
            and evidence.parent == target / "evidence" and evidence.name == run_id and run_id != ".."
            and directory == str(evidence)
            and producer["input_reports"]["before-source"]["path"] == str(evidence / "before-quickjs-source.json")
            and producer["build_directory"] == str(build_dir / run_id)
            and PurePosixPath(producer["artifacts"][0]["path"]).parent == output
            and producer["source"]["path"] == str(source)
            and PurePosixPath(producer["native_toolchain"]["original_tree"]).parents[1] == cache / "toolchains/cosmocc"
            and PurePosixPath(producer["portable_helpers"]["source"]["files"][0]["path"]).parent == helper,
            "SDK invocation conflicts with compiler input, output or evidence paths")
    # sdk.check_package compares portable identities only. Both receipts also record Ubuntu paths.
    for label, rows in (("distribution", producer["distribution"]), ("sdk.components", producer["sdk"]["components"])):
        for row in rows:
            name = row["file"]
            require(row.get("path") == f"{output}/{name}", f"{label} path differs from invocation output: {name}")
    return evidence


def check_sources(producer, locked, evidence):
    source = PurePosixPath(producer["source"]["path"])
    engine = locked.component("quickjs")
    expected = {row["path"]: row for row in engine["source"]["files"] if row["path"] in (*sdk.SOURCES, "VERSION")
                or ("/" not in row["path"] and row["path"].endswith(".h"))}
    snapshots = producer["engine_input_snapshot"]
    require([row["original"]["path"] for row in snapshots] == [str(source / name) for name in sorted(expected)],
            "QuickJS compiler input inventory mismatch")
    for row in snapshots:
        name = PurePosixPath(row["original"]["path"]).name
        require(row["retained"]["path"] == str(evidence / "engine-inputs" / name),
                "QuickJS retained input path mismatch")
        entry = expected[name]
        require(all(ref["sha256"] == entry["sha256"] and ref["size_bytes"] == entry["size"]
                    for ref in (row["original"], row["retained"])), "QuickJS compiler input differs: " + name)

    portable = producer["portable_helpers"]
    input_lock.check_portable_helper(portable, locked)
    files = portable["source"]["files"]
    base = PurePosixPath(files[0]["path"]).parent
    require(files == [dict(row, path=str(base / row["path"])) for row in locked.component("ape_helpers")["files"]]
            and portable["sha256"] == sdk.digest({k: v for k, v in portable.items() if k != "sha256"}),
            "Portable helper sources or identity mismatch")
    native = producer["native_toolchain"]
    require(native["recipe"] == native_toolchain.RECIPE == locked.value["selection"]["native_toolchain_recipe"]
            and native["source_archive_sha256"] == portable["toolchain_archive_sha256"]
            == locked.component("cosmocc")["archive"]["sha256"], "Wrong helper recipe or toolchain")
    return check_helper_dependencies(portable, native["original_tree"], locked, base)


def check_build(producer, recipe, engine, toolchain):
    # Use the producer's Ubuntu paths as data only. Never resolve them on the reader host.
    root = str(PurePosixPath(producer["toolchain_lock"]["path"]).parents[1])
    source, work = producer["source"]["path"], producer["build_directory"]
    flags = ["-Os", "-fwrapv", "-D_GNU_SOURCE", f'-DCONFIG_VERSION="{engine["version_file"]}"',
             "-I" + source, "-I" + root + "/include", "-I" + root + "/src",
             f"-ffile-prefix-map={root}=qaplet", f"-ffile-prefix-map={source}=quickjs",
             f"-ffile-prefix-map={work}=build"]
    expected = dict(flags=flags, recipe_files=recipe["files"], sdk_recipe_id=recipe["sha256"],
                    quickjs_sources=list(sdk.SOURCES), source_date_epoch=0, libc_source=toolchain["libc_source"],
                    portable_helpers_sha256=producer["portable_helpers"]["sha256"],
                    native_helpers_sha256=producer["native_toolchain"]["helper_set_sha256"])
    expected["sha256"] = sdk.digest(expected)
    require(input_lock.canonical(producer["build"]) == input_lock.canonical(expected),
            "Actual SDK build differs from the locked recipe")
    return root


def commands_match(nested, recorded):
    # The top-level command was type-checked. Python dict equality also accepts False for 0.
    return input_lock.canonical(nested) == input_lock.canonical(recorded)


def check_conversions(step, native, root, conversions_plan):
    conversions = native["conversion_commands"]
    if native["cache_reused"] is True:
        require(conversions == [], "Unexpected helper conversion commands on cache hit")
        return
    require(native["cache_reused"] is False and conversions and len(conversions) == len(conversions_plan),
            "Missing native helper conversion commands")
    original = PurePosixPath(native["original_tree"])
    stage = None
    for row, (index, name) in zip(conversions, conversions_plan):
        if stage is None:
            stage = PurePosixPath(row["argv"][-2]).parents[len(PurePosixPath(name).parts) - 1]
            require(stage.name == "tree" and stage.parent.name.startswith(".native-candidate-")
                    and stage.parent.parent == PurePosixPath(native["tree"]).parents[1],
                    "Invalid helper conversion command destination")
        actual = step(f"assimilate-{index}", root, original / "bin/ape-x86_64.elf",
                      original / "bin/assimilate", "-e", "-x", "-o", stage / name, original / name)
        require(commands_match(row, actual), "Native conversion command differs from helper record")


def check_portable_commands(step, portable, tools, root):
    work = PurePosixPath(portable["build_directory"])
    source = PurePosixPath(portable["source"]["files"][0]["path"]).parent
    loader, packer = work / "ape-aarch64.elf", work / "apelink-linux-x86_64"
    require(portable["loader"]["path"] == str(loader) and portable["packer"]["path"] == str(packer),
            "Portable helper paths differ from build directory")
    prefix = [f"-ffile-prefix-map={source}=ape-source", f"-ffile-prefix-map={work}=ape-build"]
    objects = []
    for unit in ape_helpers.LOADER_UNITS:
        stem = PurePosixPath(unit).stem
        obj = work / (stem + ".o")
        flags = ["-DNDEBUG", "-DSUPPORT_VECTOR=33", "-Wall", "-Wextra", "-Os", "-ffreestanding",
                 "-fno-asynchronous-unwind-tables", "-fno-stack-protector", "-fno-ident",
                 "-fno-gnu-unique"] if unit.endswith(".c") else []
        step("helper-" + stem, work, tools / "aarch64-linux-cosmo-gcc", "-iquote", source, "-fpie",
             "-mgeneral-regs-only", "-g", *prefix, *flags, "-MD", "-MF", f"{obj}.d", "-c", source / unit, "-o", obj)
        objects.append(obj)
    step("helper-loader-link", work, tools / "aarch64-linux-cosmo-ld.bfd", "-pie", "-static", "-nostdlib",
         "--no-dynamic-linker", "-z", "norelro", "-z", "common-page-size=0x10000",
         "-z", "max-page-size=0x10000", "-o", f"{loader}.dbg", *objects)
    step("helper-loader-strip", work, tools / "aarch64-linux-cosmo-objcopy", "-g", f"{loader}.dbg", loader)
    step("helper-loader-readelf", work, tools / "aarch64-linux-cosmo-readelf", "-h", "-l", "-d", "-r", loader)
    step("helper-patch", work / "source", "patch", "--batch", "--fuzz=0", "-p1", "-i",
         root / ape_helpers.PATCH.relative_to(ROOT).as_posix())
    objects = []
    include = tools.parent / "include"
    cc = tools / "x86_64-linux-cosmo-gcc"
    for unit in ape_helpers.PACKER_UNITS:
        stem = PurePosixPath(unit).stem
        obj = work / f"packer-{stem}.o"
        base = work / "source" if unit == "tool/build/apelink.c" else source
        step("helper-packer-" + stem, work, cc, "-fportcosmo", "-std=gnu23", "-O2" if stem == "blake2b" else "-Os",
             "-g", "-fno-pie", "-D__COSMOPOLITAN__", "-D__COSMOCC__", "-D_COSMO_SOURCE", "-nostdinc",
             "-iquote", include, "-iquote", source, "-isystem", include, "-include", "libc/integral/normalize.inc",
             "-mno-red-zone", "-mno-tls-direct-seg-refs", "-fno-semantic-interposition", "-ffunction-sections",
             "-fdata-sections", *prefix, "-MD", "-MF", f"{obj}.d", "-c", base / unit, "-o", obj)
        objects.append(obj)
    lib = tools.parent / "x86_64-linux-cosmo/lib"
    step("helper-packer-link", work, cc, "-static", "-nostdlib", "-no-pie", "-fuse-ld=bfd", "-Wl,-z,noexecstack",
         "-Wl,-z,norelro", "-Wl,--gc-sections", f"-Wl,-T,{lib}/ape.lds", "-Wl,-z,common-page-size=4096",
         "-Wl,-z,max-page-size=16384", "-o", packer, lib / "ape.o", lib / "crt.o", *objects, lib / "libcosmo.a")
    step("helper-packer-fixup", work, tools / "fixupobj", packer)
    step("helper-packer-help", work, packer, "-h")


def check_sdk_commands(step, producer, root, work, tools, output):
    # sdk.RECIPE includes the CLI and is not in archive order. Check both membership and order.
    runtime = """runtime node_resources node_abort node_timers node_buffer node_files node_stream
                 node_readline node_util node_events node_process node_process_view node_warnings node_path_url
                 loop process io stdio js_io js_async work execution node_checkpoints node_execution values
                 modules host_module events timers capabilities cjs node_module_store node_package_resolver""".split()
    units = [f"src/{name}.c" for name in runtime]
    require(set(units) | {"src/cli.c"} == {p for p in sdk.RECIPE if p.startswith("src/") and p.endswith(".c")},
            "SDK compile command inventory differs from recipe")
    source = PurePosixPath(producer["source"]["path"])
    sources = [root / unit for unit in units] + [source / unit for unit in sdk.SOURCES]
    cc = tools / "cosmocc"
    objects = []
    for i, path in enumerate(sources):
        obj = work / (path.stem + ".o")
        step(f"sdk-compile-{i}", work, cc, *producer["build"]["flags"], "-c", path, "-o", obj)
        objects.append(obj)
    public = output / "sdk"
    archive = public / "lib/libqaplet.a"
    step("process-child-compile", work, tools / "x86_64-linux-cosmo-gcc", "-Os", "-mcmodel=large", "-mabi=ms",
         "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-fno-pie", "-fno-asynchronous-unwind-tables",
         "-mno-red-zone", "-c", public / "process-child.c", "-o", work / "process-child.o")
    step("process-child-link", work, tools / "x86_64-linux-cosmo-ld", "-Ttext=0x140001000", "-e", "entry",
         *m2_process_pe.link_flags(), work / "process-child.o", "-o", work / "process-child.elf")
    step("process-child-binary", work, tools / "x86_64-linux-cosmo-objcopy", "-O", "binary", "-j", ".text",
         "-j", ".rodata", work / "process-child.elf", work / "process-child.bin")
    step("sdk-archive", work, tools / "cosmoar", "rcsD", archive, *objects)
    include = f"-I{public}/include"
    host = []
    for _, delivered, obj, label in sdk.HOST_UNITS:
        if obj is not None:
            step(label, work, cc, "-Os", "-D_GNU_SOURCE", include, f"-ffile-prefix-map={public}=sdk",
                 "-c", public / delivered, "-o", work / obj)
            host.append(work / obj)
    helpers = producer["portable_helpers"]
    for name, subdir in PRODUCTS.items():
        here = work / subdir
        if name == "qaplet-host":
            objects = host
        elif name == "qaplet":
            objects = [here / "cli.o"]
            step("cli-compile", here, cc, "-Os", "-DQAPLET_CLI_CONSOLE_BOOTSTRAP", include,
                 "-c", root / "src/cli.c", "-o", *objects)
        else:
            objects = [here / "application.o"]
            unit = "application.c" if name == "qaplet-example" else "application-m2.c"
            step(name + "-compile", here, cc, "-Os", "-D_GNU_SOURCE", include, f"-ffile-prefix-map={public}=sdk",
                 "-c", public / unit, "-o", *objects)
        binary = here / (name + ".com")
        wrap = ["-Wl,--wrap=WinMain"] if name == "qaplet" else []
        step(name + "-link", here, cc, "-Os", "-Wl,-z,max-page-size=65536", "-Wl,-Map=%.map",
             *objects, archive, *wrap, "-lm", "-lpthread", "-o", binary)
        loader = tools / "ape-x86_64.elf"
        step(name + "-repack", here, helpers["packer"]["path"], "-V", "-1", "-l", loader,
             "-l", helpers["loader"]["path"], "-M", tools / "ape-m1.c", "-o", binary,
             binary.with_suffix(".com.dbg"), binary.with_suffix(".aarch64.elf"))
        step(name + "-repacked-pecheck", here, tools / "pecheck", binary)
        for arch, suffix in (("x86_64", ".com.dbg"), ("aarch64", ".aarch64.elf")):
            step(f"{name}-{arch}-symbols", root, loader, tools / (arch + "-linux-cosmo-nm"),
                 "-g", "--defined-only", output / (name + suffix))
        step(name + "-pe-imports", root, loader, tools / "x86_64-linux-cosmo-objdump", "-p", output / binary.name)


def check_commands(producer, checkout, logs, conversions_plan):
    """Match the frozen Ubuntu producer in order, without executing any recorded argv."""
    root = PurePosixPath(checkout)
    work = PurePosixPath(producer["build_directory"])
    output = PurePosixPath(producer["artifacts"][0]["path"]).parent
    native, portable = producer["native_toolchain"], producer["portable_helpers"]
    tools = PurePosixPath(native["tree"]) / "bin"
    records = iter(producer["commands"])
    seen = {}
    inputs = producer["input_reports"]
    require(portable["build_directory"] == str(work) + "-ape-helpers", "Build command paths conflict")

    def step(label, cwd, *argv):
        record = next(records, None)
        require(record and record["cwd"] == str(cwd) and record["argv"] == list(map(str, argv))
                and record["stdout_log"] == str(logs / (label + ".stdout.log"))
                and record["stderr_log"] == str(logs / (label + ".stderr.log")),
                "Missing or inconsistent build command: " + label)
        seen[label] = record
        return record

    python = producer["commands"][0]["argv"][0]
    source_cache = PurePosixPath(producer["source"]["path"]).parents[1]
    tool_cache = PurePosixPath(native["original_tree"]).parents[1]
    digest = native["source_archive_sha256"]
    require(PurePosixPath(python).is_absolute() and PurePosixPath(python).name.startswith("python")
            and native["original_tree"] == str(tool_cache / digest / "tree")
            and native["tree"] == str(tool_cache / native["recipe"] / digest / "tree"),
            "Unexpected build command tools")

    def verify(stage):
        for key, script, option, cache in (("source", "quickjs_source", "--cache", source_cache),
                                           ("toolchain", "nightly_toolchain", "--cache-dir", tool_cache)):
            target = logs / (stage + "-" + script.replace("_", "-") + ".json")
            require(inputs[stage + "-" + key]["path"] == str(target), "Input verification command target mismatch")
            step(f"{stage}-{key}-verify", root, python, root / f"scripts/{script}.py", "verify",
                 option, cache, "--report", target)

    verify("before")
    check_conversions(step, native, root, conversions_plan)
    check_portable_commands(step, portable, tools, root)
    step("git-revision", root, "git", "rev-parse", "HEAD")
    step("git-status", root, "git", "status", "--porcelain")
    check_sdk_commands(step, producer, root, work, tools, output)
    verify("after")
    require(next(records, None) is None, "Unexpected trailing build command")
    for item, packed in zip(producer["artifacts"], producer["packing"]):
        name = item["name"]
        packing = [seen[name + suffix] for suffix in ("-link", "-repack", "-repacked-pecheck")]
        audit = [seen[name + suffix] for suffix in ("-x86_64-symbols", "-aarch64-symbols", "-pe-imports")]
        require(commands_match(packed["commands"], packing) and commands_match(item["audit"]["commands"], audit),
                "Detached packing or audit commands: " + name)


def check_inputs(producer, report):
    locked = input_lock.consume_identity(producer, report)
    require(not locked.validation, "Alpha supply requires pinned inputs")
    engine = locked.value["selection"]["quickjs"]
    source = producer["source"]
    compatibility = {key: engine[key] for key in (
        "repository", "commit", "upstream_sha256", "source_sha256", "patchset_sha256")}
    require(source["clean"] is True and source["sha256"] == engine["source_sha256"]
            and all(source[key] == engine[key] for key in ("repository", "commit", "git_tree_oid", "version_file"))
            and source["engine_compatibility_id"] == sdk.digest(compatibility)
            and source["lock_sha256"] == locked.value["manifests"]["quickjs"]["sha256"]
            and source["patches"] == locked.component("quickjs")["patches"], "QuickJS source differs from lock")
    toolchain = locked.component("cosmocc")
    require(all(producer["toolchain"][key] == toolchain[key] for key in ("archive", "source", "libc_source"))
            and input_lock.same_content(producer["toolchain_lock"], locked.value["manifests"]["cosmocc"]),
            "Toolchain provenance differs from lock")

    # recipe() checks regenerated capabilities (including the version header) without writing them.
    recipe = sdk.recipe_identity(sdk.recipe(), report["input_lock"]["input_id"])
    expected = dict(recipe, git_commit=report["source_commit"], working_tree_dirty=False)
    require(input_lock.canonical(producer["sdk_recipe"]) == input_lock.canonical(expected)
            and producer["sdk"]["recipe_id"] == recipe["sha256"], "Expected the clean checkout SDK recipe")
    root = check_build(producer, recipe, engine, toolchain)
    for rows in (producer["artifacts"], producer["packing"]):
        require([row["name"] for row in rows] == list(PRODUCTS), "Incomplete or duplicate SDK artifact set")
    contract = producer["build_input_snapshot"]["contract"]
    version_line = f"qaplet {report['version']} (Embed SDK ABI {sdk.RUNTIME_METADATA['abi_version']})\n"
    require(commands_match(contract, sdk.consumer_contract()) and
            [case for case in contract["cli_cases"] if case[0] == "version"] ==
            [["version", ["--version"], 0, version_line, ""]], "CLI version contract differs from checkout")
    inputs = producer["build_input_snapshot"]["inputs"]
    evidence = check_invocation(producer, root, locked)
    report["required_helper_inputs"] = check_sources(producer, locked, evidence)
    require(len(inputs) == len(contract["files"]), "Incomplete SDK build input snapshot")
    for ref, expected in zip(inputs, contract["files"]):
        name = expected["file"]
        require(ref["file"] == name and ref["original"]["path"] == str(PurePosixPath(root) / name)
                and ref["retained"]["path"] == str(evidence / "consumer-inputs" / name)
                and all(input_lock.same_content(ref[key], expected) for key in ("original", "retained")),
                "SDK build input snapshot mismatch: " + name)
    report.update(recipe_sha256=recipe["sha256"], quickjs=engine, producer_ci=producer["ci"],
                  command_count=len(producer["commands"]), build_recipe_sha256=producer["build"]["sha256"],
                  cli_version_contract=version_line,
                  toolchain_source=toolchain["source"]["github"], libc_source=toolchain["libc_source"]["status"],
                  signed_attestation=locked.value["selection"]["cosmocc"]["signed_attestation"])
    return toolchain, root, evidence


def check_artifacts(producer, files, report):
    artifacts, packing = producer["artifacts"], producer["packing"]
    helpers = producer["portable_helpers"]
    output = PurePosixPath(artifacts[0]["path"]).parent
    work = PurePosixPath(producer["build_directory"])
    for item, packed in zip(artifacts, packing):
        name = item["name"]
        audit = item["audit"]
        require(audit["status"] == "pass" and audit["forbidden_service_symbols"] == [],
                "Failed artifact audit: " + name)
        executable = files[name + ".com"]
        require(item["path"] == str(output / (name + ".com"))
                and packed["repacked_output"]["path"] == str(work / PRODUCTS[name] / (name + ".com"))
                and all(type(ref["size_bytes"]) is int and input_lock.same_content(ref, executable)
                        for ref in (item, packed["repacked_output"])),
                "SDK artifact differs from supplied bytes: " + name)
        require(packed["embedded_arm64_loader"] == helpers["loader"] and packed["packer"] == helpers["packer"]
                and packed["source"] == helpers["source"], "Packing helper mismatch: " + name)
        for refs, suffixes in (([item["build_commands"]], (".build-commands.log",)),
                               (audit["maps"], (".x86_64.map", ".aarch64.map")),
                               (item["headers"]["sidecars"], (".com.dbg", ".aarch64.elf"))):
            require(len(refs) == len(suffixes), "Incomplete artifact sidecars: " + name)
            for ref, suffix in zip(refs, suffixes):
                filename = name + suffix
                require(ref["path"] == str(output / filename) and input_lock.same_content(ref, files[filename]),
                        "SDK artifact sidecar differs: " + filename)
    report["executables"] = {name: files[name + ".com"] for name in PRODUCTS}


def check_delivered_sources(producer, files):
    # sdk.build compiles in the distribution, including files pulled in by other Host units.
    recipe = {row["path"]: row for row in producer["build"]["recipe_files"]}
    snapshot = {row["file"]: row["retained"] for row in producer["build_input_snapshot"]["inputs"]}
    copies = [("include/qaplet.h", "include/qaplet.h"),
              ("examples/application.c", "application.c"),
              ("examples/application-m2.c", "application-m2.c"),
              ("examples/application-node.c", "application-node.c"),
              ("examples/embed.c", "embed.c"),
              ("examples/SDK-README.md", "README.md"),
              ("compat/matrix.schema.json", "compat/matrix.schema.json"),
              *((name, name) for name in recipe if name.startswith("types/") and name.endswith(".d.ts")),
              ("tests/native/sdk_process_winchild.c", "process-child.c"),
              *((source, delivered) for source, delivered, _, _ in sdk.HOST_UNITS)]
    fixture_dirs = ("modules", "node-abort", "node-buffer", "node-fs", "node-writable",
                    "node-readable", "node-readline", "node-duplex", "node-stdio", "node-util",
                    "node-path-url", "node-format", "node-package", "node-exit", "node-checkpoints",
                    "node-timers", "node-execution")
    prefixes = tuple("tests/fixtures/" + name + "/" for name in fixture_dirs)
    fixtures = {path.removeprefix("tests/fixtures/"): path for path in recipe if path.startswith(prefixes)}
    fixtures.update({"m2-example-input.bin": "tests/fixtures/sdk/m2-example-input.bin",
                     "node-tty/tty-sdk.mjs": "tests/fixtures/node-oracle/tty-sdk.mjs",
                     "node-writable/default-hard-limits.mjs":
                         "tests/fixtures/node-oracle/writable-default-hard-limits.mjs"})
    delivered = {path[4:] for path in files if (path.startswith(("sdk/modules/", "sdk/node-")) and "/" in path[4:])
                 or path == "sdk/m2-example-input.bin"}
    require(delivered == set(fixtures), "Distributed SDK fixture inventory differs from recipe")
    copies.extend((source, name) for name, source in fixtures.items())
    for source, name in copies:
        member = "sdk/" + name
        require(member in files and input_lock.same_content(files[member], recipe[source])
                and input_lock.same_content(files[member], snapshot[source]),
                "Distributed compiler input differs from recipe or snapshot: " + member)


def check_distribution(producer, directory, report):
    archive = selected_file(str(Path(directory) / "qaplet-sdk.zip"), Path.cwd())
    root = archive.parent
    rows = producer["distribution"]
    expected = {row["file"]: row for row in rows}
    require(len(expected) == len(rows) and rows, "Missing or duplicate distribution entries")
    # Check the physical directory first, including links and files omitted from the receipt.
    files = {}
    for entry in evidence_store.inventory(root):
        if entry["kind"] == "file":
            name = entry["path"]
            actual = {"sha256": entry["sha256"], "size_bytes": entry["size"]}
            require(entry["nlink"] == 1 and name in expected and input_lock.same_content(actual, expected[name]),
                    "Unexpected, linked or changed distribution file: " + name)
            files[name] = actual
    missing = expected.keys() - files.keys()
    require(not missing, "Missing distribution files: " + ", ".join(sorted(missing)))

    package = producer["package"]
    require(package["file"] == archive.name and package["format"] == "zip"
            and package["manifest"] == {"file": "sdk/manifest.json", **files["sdk/manifest.json"]},
            "Expected the original SDK ZIP and manifest")
    sdk.check_package(producer, root)
    manifest = parse_evidence_json((root / "sdk/manifest.json").read_bytes())
    require(manifest["name"] == "qaplet-embed-sdk" and manifest["version"] == report["version"]
            and files["sdk/compat/matrix.json"]["sha256"] == report["matrix_sha256"],
            "Packaged SDK version or capability matrix differs from checkout")
    require(type(producer["sdk"]["abi_version"]) is int
            and producer["sdk"]["abi_version"] == manifest["abi_version"], "SDK ABI mismatch")
    check_delivered_sources(producer, files)
    check_artifacts(producer, files, report)
    helpers = producer["portable_helpers"]
    require(input_lock.same_content(helpers["loader"], files["ape-aarch64.elf"])
            and helpers["loader_loads"] == ape_helpers.loads((root / "ape-aarch64.elf").read_bytes(), require_arm64=True),
            "ape-aarch64.elf differs from portable helper metadata")
    report.update(sdk_archive=files[archive.name], sdk_manifest=files["sdk/manifest.json"],
                  sdk_abi=manifest["abi_version"], cli=files["qaplet.com"], loader=files["ape-aarch64.elf"],
                  member_count=len(package["members"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True, help="Full selected product SHA")
    parser.add_argument("--build-report", required=True, help="Original SDK build report")
    parser.add_argument("--build-sha256", required=True, help="Independently retained digest of that report")
    parser.add_argument("--artifact-dir", required=True, help="Complete producer artifacts/ including qaplet-sdk.zip")
    parser.add_argument("--toolchain-archive", required=True, help="Original locked cosmocc ZIP")
    args = parser.parse_args()
    # Required inputs can be checked against the locked recipe. Fast omits this run's .d files.
    report = dict(scope="alpha-sdk-supply", target_version=TARGET, status="fail", supply_status="fail",
                  producer_depfiles="unproven",
                  preview_ready=False, release_ready=False, source_commit=args.source_commit,
                  build_sha256=args.build_sha256, evaluator=identity(Path(__file__)))
    try:
        report.update(sdk.runtime_identity())
        version = report["version"]
        producer = read_producer(args)
        toolchain, checkout, evidence = check_inputs(producer, report)
        original = selected_file(args.toolchain_archive, Path.cwd())
        report["toolchain_archive"] = checked_identity(original, toolchain["archive"])
        check_distribution(producer, args.artifact_dir, report)
        conversions_plan = check_native_helpers(original, toolchain, producer["native_toolchain"])
        check_commands(producer, checkout, evidence, conversions_plan)
        report["supply_status"] = "pass"
        require(version == TARGET, f"Declared version {version} differs from Alpha target {TARGET}")
        report.update(status="pass", reason="Supply integrity and declared version verified")
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, RuntimeError,
            sdk.BuildError, struct.error, zipfile.BadZipFile, zlib.error) as error:
        report["reason"] = str(error)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
