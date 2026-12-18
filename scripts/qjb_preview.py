# SPDX-License-Identifier: MIT
"""Build hosts on Ubuntu or embed a trusted QJB on Windows or Linux."""
import argparse
import os
from pathlib import Path
import shutil
import tempfile

import build_ape as ape
import qjb
import qjb_embed
from foundation import ROOT


def build(output, *, m4=False):
    import crypto_sha256
    import sdk
    from workflow_support import workspace

    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    logs = output / "logs"
    logs.mkdir()
    cache = Path(workspace(ROOT)["cache_root"])
    args = argparse.Namespace(source_cache=cache / "quickjs",
                              toolchain_cache=cache / "toolchains/cosmocc",
                              helper_source_cache=cache / "sources/ape-loader",
                              timeout=90, compile_timeout=180)
    report = dict(report_id="preview", commands=[], input_reports={}, host=ape.host_facts())
    original = ape.verify_inputs(args, report, logs)
    tree = ape.native_toolchain(args, report, logs, original)
    engine = Path(report["source"]["path"])
    with tempfile.TemporaryDirectory() as scratch:
        work = args.build_dir = Path(scratch)
        helpers = ape.prepare_portable_helpers(args, report, logs, tree)
        env = dict(os.environ, TMPDIR=scratch, LC_ALL="C", TZ="UTC", SOURCE_DATE_EPOCH="0")
        flags = ["-Os", "-fwrapv", "-D_GNU_SOURCE",
                 '-DCONFIG_VERSION="' + (engine / "VERSION").read_text().strip() + '"',
                 "-I" + str(engine), "-I" + str(ROOT / "include"), "-I" + str(ROOT / "src"),
                 "-I" + str(ROOT), f"-ffile-prefix-map={ROOT}=qaplet",
                 f"-ffile-prefix-map={engine}=quickjs"]
        provider = []
        if m4:
            import m4_provider
            options, provider = m4_provider.build(work, cache, tree)
            flags.extend([*options, "-DQAPLET_M4_TLS", "-DQAPLET_TCP_M2"])
        else:
            crypto_sha256.inputs()
        sources = [ROOT / p for p in sdk.RECIPE
                   if p.startswith("src/") and p.endswith(".c") and p != "src/cli.c"]
        sources.extend(engine / name for name in ape.SOURCES)
        sources.extend(ROOT / "src" / name for name in
                       ("qjb_index.c", "qjb_mount.c", "qjb_app.c", "qjb_verify.c", "crypto_sha256.c"))
        vendor = crypto_sha256.VENDOR
        if m4:
            sources.extend(ROOT / "src" / name for name in
                           ("crypto_provider.c", "tcp_transport.c", "tcp_client.c", "dns_lookup.c",
                            "dns_work.c", "tls_client.c", "http_response.c"))
        else:
            sources.extend(vendor / name for name in ("sha256.c", "zeroize.c", "notice.c"))
        objects = []
        for path in sources:
            obj = work / (path.stem + ".o")
            extra = []
            if path.parent == vendor or path.name in ("crypto_sha256.c", "qjb_verify.c"):
                extra = ["-D_COSMO_SOURCE", "-include", "stdbool.h"]
            ape.run(report, logs, "compile-" + path.stem,
                    [tree / "bin/cosmocc", *flags, *extra, "-c", path, "-o", obj], 180, work, env)
            objects.append(obj)
        archive = work / "runtime.a"
        ape.run(report, logs, "archive", [tree / "bin/cosmoar", "rcsD", archive, *objects], 120, work, env)
        if m4:
            probe = work / "tls_main.o"
            ape.run(report, logs, "tls-probe",
                    [tree / "bin/cosmocc", *flags, "-c", ROOT / "tests/native/tls_client.c", "-o", probe],
                    180, work, env)
            ape.link_portable(args, report, logs, tree, helpers, "tls-client",
                              [probe, archive], output / "tls-client.com", work, env,
                              libraries=(*provider, "-lm", "-lpthread"))
            ape.headers(output / "tls-client.com", ())
        for name, options in (("qaplet", []), ("app-host", ["-DQAPLET_PORTABLE_APP"])):
            obj = work / (name + ".o")
            binary = work / (name + ".com")
            ape.run(report, logs, "cli-" + name,
                    [tree / "bin/cosmocc", "-Os", "-DQAPLET_CLI_CONSOLE_BOOTSTRAP", "-DQAPLET_PORTABLE",
                     *options, "-I" + str(ROOT / "include"), "-c", ROOT / "src/cli.c", "-o", obj],
                    90, work, env)
            link_tmp = work / (name + "-link")
            link_tmp.mkdir()
            ape.link_portable(args, report, logs, tree, helpers, name, [obj, archive], binary, work,
                              dict(env, TMPDIR=str(link_tmp)),
                              libraries=("-Wl,--wrap=WinMain", *provider, "-lm", "-lpthread"))
            ape.headers(binary, ())
            for arch, suffix in (("x86_64", "*.com.dbg.map"), ("aarch64", "*.aarch64.elf.map")):
                maps = list(link_tmp.glob(suffix))
                if len(maps) != 1:
                    raise ape.BuildError(f"Expected one {arch} link map, got {list(link_tmp.iterdir())}")
                shutil.copyfile(maps[0], logs / f"{name}.{arch}.map")
            shutil.copy(binary, output / binary.name)
            print(ape.sha256(binary), binary.name)


def compile_app(host, package, output):
    if qjb.plain_stat(package).st_size > 16 << 20:
        raise ValueError("Preview QJB limit is 16 MiB")
    result = qjb.verify(package)
    qjb.check_portable(result)
    if not result["manifest"]["entry"].endswith((".mjs", ".cjs")):
        raise ValueError("Preview entry must be .mjs or .cjs")
    qjb_embed.embed(host, package, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    if (ROOT / "src/qjb_app.c").is_file():
        producer = commands.add_parser("build", help="Build both hosts with pinned inputs from .cache")
        producer.add_argument("-o", "--output", type=Path, required=True, help="New output directory")
        producer.add_argument("--m4-provider", action="store_true", help="Opt in to the private M4 candidate and TLS probe")
    compiler = commands.add_parser("compile", help="Embed into the supplied trusted app-host.com")
    compiler.add_argument("package", type=Path)
    compiler.add_argument("--host", type=Path, required=True)
    compiler.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.output, m4=args.m4_provider)
        else:
            compile_app(args.host, args.package, args.output)
    except (OSError, RuntimeError, ValueError, qjb.QjbError, ape.BuildError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
