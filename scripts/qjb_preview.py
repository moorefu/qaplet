# SPDX-License-Identifier: MIT
"""Build hosts on Ubuntu or embed a trusted QJB on Windows or Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

import build_ape as ape
import qjb
import qjb_embed
from foundation import ROOT


def npm_header(cache, dest):
    """Turn the verified M3 originals into a bounded offline lookup table."""
    import gzip
    import io
    import tarfile
    import npm_inputs
    from qjb_zip import validate_path

    def digest(raw):
        return "{{" + ",".join(map(str, bytes.fromhex(raw))) + "}}"

    lock = npm_inputs.read_lock(npm_inputs.LOCK)
    packages = lock["packages"]
    names = sorted(packages)
    rows = []
    groups = []
    for name in names:
        package = packages[name]
        archive = package["archive"]
        files, _ = npm_inputs.verify_package(name, package, cache, lock["limits"])
        raw = npm_inputs.original(cache / archive["file"], lock["limits"]["archive_bytes"])
        if hashlib.sha256(raw).hexdigest() != archive["sha256"]:
            raise ValueError("Changed npm input")
        with gzip.open(io.BytesIO(raw)) as stream:
            data = stream.read(lock["limits"]["expanded_bytes"] + 1)
        if len(data) > lock["limits"]["expanded_bytes"]:
            raise ValueError("Oversized npm tar")
        start = len(rows)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
            for item in tar:
                if item.isdir():
                    continue
                relative = item.name.removeprefix("package/")
                member = "app/node_modules/" + name + "/" + relative
                validate_path(member)
                if (not item.isfile() or not item.name.startswith("package/") or not member.isascii()
                        or files[relative] != data[item.offset_data:item.offset_data + item.size]):
                    raise ValueError("Invalid pinned tar member")
                rows.append(f"{{{json.dumps(member)}, {item.offset_data}, {item.size}, "
                            f"{digest(hashlib.sha256(files[relative]).hexdigest())}}}")
        if len(rows) - start != len(files):
            raise ValueError("Missing npm member")
        mask = sum(1 << names.index(dep) for dep in package["dependencies"])
        pending, closure, dirs = {name}, set(), set()
        while pending:
            selected = pending.pop()
            closure.add(selected)
            pending.update(set(packages[selected]["dependencies"]) - closure)
            for path in packages[selected]["files"]:
                dirs.update((Path("node_modules") / selected / path).parents)
        groups.append(f'{{"{name}", "{package["version"]}", "{archive["file"]}", '
                      f'{len(raw)}, {len(data)}, {start}, {len(rows)-start}, {mask}, {len(dirs)-1}, {digest(archive["sha256"])}}}')
    dest.write_text("static const pinned_file files[] = {\n" + ",\n".join(rows) +
                    "\n};\nstatic const pinned_package packages[] = {\n" + ",\n".join(groups) +
                    "\n};\n", encoding="ascii")


def gui_subsystem_offset(host):
    """Check this pinned, unsigned PE32+ app host before binding its digest."""
    import struct
    if not host.startswith(b"MZqFpD='") or len(host) < 64:
        raise ValueError("Expected fat APE host")
    pe, = struct.unpack_from("<I", host, 60)
    if not 64 <= pe <= min(len(host), 1 << 20) - 152:
        raise ValueError("Bad host PE header")
    if (host[pe:pe+6] != b"PE\0\0\x64\x86" or
            struct.unpack_from("<H", host, pe+20)[0] != 128 or
            struct.unpack_from("<H", host, pe+24)[0] != 0x20B or
            struct.unpack_from("<I", host, pe+132)[0] != 2 or
            struct.unpack_from("<H", host, pe+92)[0] != 3):
        raise ValueError("Expected unsigned x64 console host with two directories")
    return pe + 92


def template_header(host, dest, *, app_modes=False):
    """Bind the command to the exact verified host produced by this build."""
    from qjb_offsets import _host_directory
    data = host.read_bytes()
    with host.open("rb") as source:
        offset, count = _host_directory(source, len(data))
    digest = ",".join(map(str, hashlib.sha256(data).digest()))
    prefix = ""
    if app_modes:
        subsystem = gui_subsystem_offset(data)
        if subsystem + 2 > offset:
            raise ValueError("Subsystem outside host prefix")
        prefix = f"#define QAPLET_GUI_OFFSET {subsystem}u\n"
    dest.write_text(f"{prefix}static const qjb_template app_template = "
                    f"{{{len(data)}, {offset}, {count}, {{{{{digest}}}}}}};\n", encoding="ascii")


def add_installer_capabilities(matrix, *, large_archives=False):
    import capabilities

    modules = {
        "qaplet:fs": ("fs", "Local host paths only. File replacement is separate from directory sync. "
                      "Recursive copy requires a fresh destination."),
        "qaplet:compression": ("codec", "Synchronous gzip and gunzip, XZ decode only. "
                               "Output limited to 256 MiB. File output requires a new destination."),
        "qaplet:archive": ("archive", "Restricted ZIP, TAR, tar.gz and tar.xz. Extraction requires a trusted "
                           "SHA-256 and a new directory. TAR symlinks require explicit opt-in."),
    }

    def entry(module, dimension, path, shape, difference, *, declaration="", platform="all", status="partial"):
        case = "installer-" + modules[module][0]
        matrix["entries"].append(dict(
            id="-".join(filter(None, (case, dimension, path))), module=module, dimension=dimension, path=path,
            modes=["node"], profiles=[matrix["profile"]], platforms=[platform], status=status,
            execution="not_run", shape=shape, callable=shape == "function", declaration=declaration,
            cases=[case], evidence=[], difference=difference))

    for module, (fixture, limits) in modules.items():
        matrix["builtins"].append(dict(id=module, bare=False, registered=True, provider="installer"))
        matrix["cases"].append(dict(id="installer-" + fixture, source=f"tests/fixtures/installer/{fixture}.mjs",
                                    seam=limits))
        entry(module, "module", "", "module", "Installer only. Node-mode ESM import by exact name. " + limits)
    for module, name, shape, declaration in capabilities.installer_exports():
        limits = modules[module][1]
        if module == "qaplet:fs" and name == "openResource":
            limits = ("Trusted STORE index only. Bounded verified copies, two 256 KiB cache slots. "
                      "External assets.qap or compiled application. Explicit close required.")
        if module == "qaplet:archive" and name == "configureLimits":
            limits = ("Seal once before first archive use. Default input/decoded/file/entries/depth/XZ "
                      "128 MiB/256 MiB/64 MiB/12000/32/16 MiB. " +
                      ("Build ceilings 1 GiB/3 GiB/640 MiB/32768/48/32 MiB." if large_archives
                       else "Build ceilings equal defaults."))
        entry(module, "export", name, shape, limits, declaration=declaration)
    entry("qaplet:fs", "platform", "syncDirectorySync", "profile",
          "Windows directory sync throws ENOTSUP.", platform="win-x64", status="unsupported")
    entry("qaplet:fs", "platform", "symlinkSync", "profile",
          "Windows file links only. Without Developer Mode or privilege, creation can fail with EPERM. "
          "This also limits cpSync when copying links.", platform="win-x64")
    entry("qaplet:fs", "platform", "chmodSync", "profile",
          "Windows cannot preserve full POSIX mode bits.", platform="win-x64")
    entry("qaplet:archive", "platform", "extractSync.allowSymlinks", "profile",
          "Windows can inspect permitted TAR links but cannot extract symlinks.",
          platform="win-x64", status="unsupported")
    entry("qaplet:archive", "platform", "extractSync.mode", "profile",
          "Windows extraction does not restore POSIX executable bits.", platform="win-x64")


def add_network_capabilities(matrix):
    import capabilities
    case = "network-client"
    matrix["cases"].append(dict(id=case, source="tests/fixtures/network/client.mjs",
                                seam="Opt-in local client, explicit PEM trust, bounded HTTP/1.1"))
    for module in matrix["builtins"]:
        key = module["id"]
        if key not in capabilities.NETWORK_MODULES:
            continue
        module.update(registered=True, provider="network")
        matrix["entries"].append(dict(
            id="m4-" + key[5:].replace("/", "-"), module=key, dimension="module", path="",
            modes=["node"], profiles=[matrix["profile"]], platforms=["all"],
            status="partial", execution="not_run", shape="module", callable=False,
            declaration="", cases=[case], evidence=[],
            difference="Experimental network subset. Explicit PEM trust for TLS. Local TCP and HTTP servers only."))


def crypto_headers(work, *, installer=False, large_archives=False, m4=False):
    """Generate a separate portable capability identity. The SDK stays unchanged."""
    import capabilities
    matrix = json.loads((ROOT / "compat/matrix.json").read_bytes())
    crypto = next(b for b in matrix["builtins"] if b["id"] == "node:crypto")
    crypto.update(registered=True, provider="crypto")
    exports = capabilities.crypto_exports(m4)
    cases = ['crypto-stream', 'crypto-vectors', 'crypto-subset']
    if m4:
        for case, extension in [('legacy-hash', 'mjs'), ('legacy-hash-limits', 'cjs')]:
            matrix['cases'].append(dict(id=case, source=f'tests/fixtures/network/{case}.{extension}',
                                        seam='Network legacy protocol digests and bounded random fills'))
            cases.append(case)
    limits = {
        'randomBytes': 'Network synchronous random bytes only, 0 to 4096 bytes.',
        'randomFillSync': 'Network Buffer or Uint8Array byte range only, 0 to 8192 bytes.',
    }
    hash_scope = ('Network SHA-1 for legacy protocols, SHA-256/384/512. Hex, base64 or Buffer output. '
                  if m4 else 'Portable opt-in SHA-256. Hex or Buffer output. ')
    for name, (shape, declaration) in exports.items():
        matrix["entries"].append(dict(
            id="crypto-" + name, module="node:crypto", dimension="export", path=name,
            modes=["node"], profiles=["qaplet-node-initial"], platforms=["all"],
            status="partial", execution="not_run", shape=shape, callable=shape == "function",
            declaration=declaration, cases=cases, evidence=[],
            difference=limits.get(name, hash_scope + "UTF-8 strings, Buffer or Uint8Array input. "
                                  "Detached views rejected. After digest, TypeError instead of Node Error.")))
    if installer:
        add_installer_capabilities(matrix, large_archives=large_archives)
    if m4:
        from embed_builtins import network_header
        network_header(work / "network_source.h")
        add_network_capabilities(matrix)
    raw = json.dumps(matrix, ensure_ascii=True, separators=(",", ":")).encode()
    generated = capabilities.outputs(capabilities.validate(matrix, node_crypto=True, installer=installer, m4=m4), raw)
    (work / "matrix.json").write_bytes(raw)
    for header in ("capabilities_generated.h", "version_generated.h"):
        (work / header).write_bytes(generated["src/" + header].encode())
    declarations = [
        "// Opt-in portable build. Include types/node-buffer.d.ts.",
        "interface QapletSHA256 {",
        '  update(data: string | Uint8Array, encoding?: "utf8" | "utf-8"): this;',
        '  digest(): QapletBuffer;',
        '  digest(encoding: "hex" | "base64"): string;' if m4 else '  digest(encoding: "hex"): string;',
        "}",
    ]
    for name in ("node:crypto", "crypto"):
        declarations.extend([
            'declare module "' + name + '" {',
            *(f'  export const {key}: {declaration};' for key, (_, declaration) in exports.items()
              if key != 'default'),
            '  const crypto: ' + exports["default"][1] + ';',
            '  export default crypto;',
            '}',
        ])
    (work / "node-crypto.d.ts").write_bytes(("\n".join(declarations) + "\n").encode())
    from embed_builtins import generate
    generate(check=True)


def check_factory(report, logs, compiler, flags, archive, work, env, output, libraries):
    """Link the fault-injection fixture only into a separate test executable."""
    probe = work / "builtin-factory.com"
    extra = []
    if "-DQAPLET_INSTALLER" in flags:
        import tarfile
        with tarfile.open(work / "archive-error.tar", "w") as stream:
            stream.addfile(tarfile.TarInfo("../bad"))
        import io
        for codec in ("gz", "xz"):
            with tarfile.open(work / f"archive-test.tar.{codec}", f"w:{codec}") as stream:
                item = tarfile.TarInfo("file")
                item.size = 65536
                stream.addfile(item, io.BytesIO(bytes(item.size)))
        extra.extend(["-Wl,--wrap=JS_NewStringLen", "-Wl,--wrap=js_malloc_rt",
                      "-Wl,--wrap=install_decoder_open", "-Wl,--wrap=install_decoder_step"])
    ape.run(report, logs, "factory-test-link",
            [compiler, *flags, "-D_COSMO_SOURCE", "-include", "stdbool.h",
             ROOT / "tests/native/builtin_factory.c", archive,
             "-Wl,--wrap=js_mallocz", "-Wl,--wrap=js_free_rt",
             "-Wl,--wrap=JS_NewArrayBufferCopy", *extra,
             *libraries, "-lm", "-lpthread", "-o", probe], 90, work, env)
    ape.run(report, logs, "factory-test", ["/bin/bash", probe], 30, work, env)
    shutil.copyfile(probe, output / probe.name)


def link_network_probes(report, logs, compiler, flags, archive, work, env, output, libraries):
    """Exercise the exact private runtime archive. No probe enters either CLI."""
    probes = output / "probes"
    probes.mkdir()
    for name in ("crypto_provider", "dns_lookup", "dns_work", "tcp_transport", "tcp_client"):
        target = work / ("test-" + name + ".com")
        wrappers = ["-Wl,--wrap=getaddrinfo", "-Wl,--wrap=freeaddrinfo"] if name.startswith("dns") else []
        ape.run(report, logs, "probe-" + name,
                [compiler, *flags, "-D_COSMO_SOURCE", "-include", "stdbool.h",
                 ROOT / f"tests/native/{name}.c", "-Wl,-u,qaplet_psa_calloc", archive, *wrappers, *libraries,
                 "-lm", "-lpthread", "-o", target], 90, work, env)
        shutil.copy(target, probes / target.name)


def build(output, *, node_crypto=False, check_builtins=False, installer=False, large_archives=False,
          m4=False, app_modes=False, local_deps=None):
    import capabilities
    capabilities.generate(check=True)
    if large_archives and not installer:
        raise ValueError("--large-archives requires --installer")
    node_crypto = node_crypto or installer or m4
    if check_builtins and not node_crypto:
        raise ValueError("--check-builtins requires --node-crypto")
    import crypto_sha256
    import sdk
    from product_workspace import build_cache

    cache = build_cache(ROOT)
    if local_deps is not None:
        from local_deps import LocalDeps, validate
        validate(cache, local_deps, [output])
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    logs = output / "logs"
    logs.mkdir()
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
        npm_header(cache / "npm-m3-02", work / "qjb_npm.h")
        helpers = ape.prepare_portable_helpers(args, report, logs, tree)
        env = dict(os.environ, TMPDIR=scratch, LC_ALL="C", TZ="UTC", SOURCE_DATE_EPOCH="0")
        flags = ["-Os", "-fwrapv", "-D_GNU_SOURCE",
                 '-DCONFIG_VERSION="' + (engine / "VERSION").read_text().strip() + '"',
                 "-I" + str(engine), "-I" + str(ROOT / "include"), "-I" + str(ROOT / "src"),
                 "-I" + str(ROOT), f"-ffile-prefix-map={ROOT}=qaplet",
                 f"-ffile-prefix-map={engine}=quickjs"]
        if app_modes:
            flags.append("-DQAPLET_APP_MODES")
        local = None
        if local_deps is not None:
            profile = dict(builder="qjb_preview", node_crypto=node_crypto, m4=m4, installer=installer,
                           large_archives=large_archives, app_modes=app_modes, check_builtins=check_builtins)
            local = LocalDeps(cache, local_deps, work, report, profile)
        provider = []
        if m4:
            import m4_provider
            options, provider = m4_provider.build(work, cache, tree, local=local)
            flags.extend([*options, "-DQAPLET_M4_TLS", "-DQAPLET_TCP_M2"])
        else:
            crypto_sha256.inputs()
        sources = [ROOT / p for p in sdk.RECIPE
                   if p.startswith("src/") and p.endswith(".c") and p != "src/cli.c"]
        sources.extend(engine / name for name in ape.SOURCES)
        sources.extend(ROOT / "src" / name for name in
                       ("qjb_build.c", "qjb_pack.c", "qjb_npm.c", "qjb_dependencies.c", "qjb_index.c", "qjb_mount.c", "qjb_app.c", "qjb_verify.c", "crypto_sha256.c"))
        version = []
        if node_crypto:
            crypto_headers(work, installer=installer, large_archives=large_archives, m4=m4)
            shutil.copyfile(work / "node-crypto.d.ts", output / "node-crypto.d.ts")
            shutil.copyfile(work / "matrix.json", output / "matrix.json")
            version = ["-include", str(work / "version_generated.h")]
            flags.extend(["-DQAPLET_NODE_CRYPTO", "-I" + str(work)])
            sources.append(ROOT / "src/node_crypto.c")
        libraries = []
        if installer:
            if large_archives:
                flags.append("-DQAPLET_LARGE_ARCHIVES")
            import installer_deps
            prefix = work / "installer"
            manifest = local.installer(cache, prefix) if local else installer_deps.prepare(cache, prefix)
            (logs / "installer.json").write_text(json.dumps(manifest, indent=2) + "\n")
            flags.extend(["-DQAPLET_INSTALLER", "-I" + str(prefix / "include")])
            sources.extend(ROOT / "src" / name for name in
                           ("installer.c", "install_fs.c", "install_codec.c", "install_archive.c"))
            libraries = [str(prefix / "lib" / name) for name in ("libarchive.a", "liblzma.a")]
        elif m4:
            flags.append("-DQAPLET_GZIP_ONLY")
            sources.append(ROOT / "src/install_codec.c")
        vendor = crypto_sha256.VENDOR
        if m4:
            sources.extend(ROOT / "src" / name for name in
                           ("crypto_provider.c", "tcp_transport.c", "tcp_client.c", "dns_lookup.c",
                            "dns_work.c", "tls_client.c", "http_response.c", "network.c", "net_socket.c", "tls_memory.c"))
        else:
            sources.extend(vendor / name for name in ("sha256.c", "zeroize.c", "notice.c"))
        objects = []
        for path in sources:
            obj = work / (path.stem + ".o")
            extra = ["-D_COSMO_SOURCE", "-I" + str(work)] if path.name == "qjb_npm.c" else []
            if node_crypto and path.name == "capabilities.c":
                extra = ["-include", str(work / "capabilities_generated.h")]
            if node_crypto and path.name == "node_process.c":
                extra = version
            if node_crypto and path.name == "node_crypto.c":
                extra = ["-D_COSMO_SOURCE", "-include", "stdbool.h"]
            if path.name.startswith("install"):
                extra = ["-D_COSMO_SOURCE", "-DLIBARCHIVE_STATIC", "-include", "stdbool.h"]
            if path.parent == vendor or path.name in ("crypto_sha256.c", "qjb_verify.c"):
                extra = ["-D_COSMO_SOURCE", "-include", "stdbool.h"]
            if local and path.parent == engine:
                local.quickjs(report, logs, "compile-" + path.stem, path, obj, 180)
            else:
                ape.run(report, logs, "compile-" + path.stem,
                        [tree / "bin/cosmocc", *flags, *extra, "-c", path, "-o", obj], 180, work, env)
            objects.append(obj)
        archive = work / "runtime.a"
        ape.run(report, logs, "archive", [tree / "bin/cosmoar", "rcsD", archive, *objects], 120, work, env)
        libraries.extend(provider)
        if check_builtins and m4:
            link_network_probes(report, logs, tree / "bin/cosmocc", flags, archive, work, env, output, libraries)
        if m4:
            probe = work / "tls_main.o"
            ape.run(report, logs, "tls-probe",
                    [tree / "bin/cosmocc", *flags, "-c", ROOT / "tests/native/tls_client.c", "-o", probe],
                    180, work, env)
            ape.link_portable(args, report, logs, tree, helpers, "tls-client",
                              [probe, archive], output / "tls-client.com", work, env,
                              libraries=(*libraries, "-lm", "-lpthread"))
            ape.headers(output / "tls-client.com", ())
        if check_builtins:
            check_factory(report, logs, tree / "bin/cosmocc", flags, archive, work, env, output, libraries)
        for name, options in (("app-host", ["-DQAPLET_PORTABLE_APP"]), ("qaplet", ["-DQAPLET_BUILDER"])):
            if name == "qaplet":
                template_header(output / "app-host.com", work / "qjb_template.h", app_modes=app_modes)
                options.append("-I" + str(work))
                if installer:
                    options.append("-DQAPLET_RESOURCE_COMMANDS")
            if app_modes:
                options.append("-DQAPLET_APP_MODES")
            obj = work / (name + ".o")
            binary = work / (name + ".com")
            ape.run(report, logs, "cli-" + name,
                    [tree / "bin/cosmocc", "-Os", "-DQAPLET_CLI_CONSOLE_BOOTSTRAP", "-DQAPLET_PORTABLE",
                     *version, *options, "-I" + str(ROOT / "include"), "-c", ROOT / "src/cli.c", "-o", obj],
                    90, work, env)
            link_tmp = work / (name + "-link")
            link_tmp.mkdir()
            ape.link_portable(args, report, logs, tree, helpers, name, [obj, archive], binary, work,
                              dict(env, TMPDIR=str(link_tmp)),
                              libraries=("-Wl,--wrap=WinMain", *libraries, "-lm", "-lpthread"))
            ape.headers(binary, ())
            for arch, suffix in (("x86_64", "*.com.dbg.map"), ("aarch64", "*.aarch64.elf.map")):
                maps = list(link_tmp.glob(suffix))
                if len(maps) != 1:
                    raise ape.BuildError(f"Expected one {arch} link map, got {list(link_tmp.iterdir())}")
                shutil.copyfile(maps[0], logs / f"{name}.{arch}.map")
            destination = output / binary.name
            if name == "qaplet" and installer:
                worker = work / "resource-cli.qjb"
                qjb.pack(ROOT / "scripts/resource_cli", worker, "main.mjs")
                qjb_embed.embed_builder(binary, worker, destination)
            else:
                shutil.copy(binary, destination)
            print(ape.sha256(destination), binary.name)
        if m4:
            m4_provider.inventory(output, logs)
        qjb_embed.embed_tool(output / "qaplet.com", output / "app-host.com", output / "qaplet-one.com")
        if local:
            ape.verify_inputs(args, report, logs, stage="after")
            ape.recheck_native_toolchain(report["native_toolchain"], original, ape.component("cosmocc"))
            (logs / "local-deps.json").write_text(json.dumps(local.finish(), indent=2) + "\n")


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
        producer.add_argument("--local-deps", metavar="seed|SHA256",
                              help="Development only. Seed or reuse your own pinned third-party objects")
        producer.add_argument("--large-archives", action="store_true",
                              help="Allow a larger explicit Runtime archive profile (requires --installer)")
        producer.add_argument("--app-modes", action="store_true", help="Enable CLI, GUI and foreground service compile modes")
        producer.add_argument("--installer", action="store_true", help="Include installer modules and Node crypto")
        producer.add_argument("--node-crypto", action="store_true", help="Build the Alpha.3 SHA-256 experiment")
        producer.add_argument("--check-builtins", action="store_true",
                              help="Link and run the private --node-crypto factory test separately")
        producer.add_argument("-o", "--output", type=Path, required=True, help="New output directory")
        producer.add_argument("--m4-provider", action="store_true", help="Include experimental network clients, Node crypto and a separate TLS probe")
    compiler = commands.add_parser("compile", help="Embed into the supplied trusted app-host.com")
    compiler.add_argument("package", type=Path)
    compiler.add_argument("--host", type=Path, required=True)
    compiler.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.output, node_crypto=args.node_crypto, check_builtins=args.check_builtins,
                  installer=args.installer, large_archives=args.large_archives, m4=args.m4_provider,
                  app_modes=args.app_modes, local_deps=args.local_deps)
        else:
            compile_app(args.host, args.package, args.output)
    except (OSError, RuntimeError, ValueError, qjb.QjbError, ape.BuildError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
