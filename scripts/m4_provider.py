# SPDX-License-Identifier: MIT
"""Opt-in Ubuntu build. No downloads and no changes to the SDK input lock."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile

import build_ape as ape
from foundation import ROOT
from product_workspace import build_cache

LOCK = ROOT / "toolchains/m4-tls-candidate.lock.json"
FLAGS = ["-DMBEDTLS_THREADING_C", "-DMBEDTLS_THREADING_PTHREAD"]


def checked_archive(archive, lock):
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size != lock["size_bytes"]:
        raise ValueError("Missing or mismatched complete Mbed TLS source archive")
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != lock["sha256"]:
        raise ValueError("Mbed TLS source digest mismatch")
    return data


def check_component(record, license_data, header):
    if hashlib.sha256(license_data).hexdigest() != record["license_sha256"]:
        raise ValueError("Mismatched upstream license")
    version = re.search(r'^#define\s+' + record["macro"] + r'\s+"([^"]+)"', header, re.M)
    if not version or version[1] != record["version"]:
        raise ValueError("Mismatched upstream version")


def unpack(archive, dest):
    lock = json.loads(LOCK.read_bytes())
    data = checked_archive(archive, lock)
    top = lock["archive"].removesuffix(".tar.bz2")
    dest.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:bz2") as package:
        for item in package:
            path = PurePosixPath(item.name)
            if (not path.parts or path.parts[0] != top or ".." in path.parts
                    or not (item.isfile() or item.isdir())):
                raise ValueError("Invalid upstream member")
            target = dest / path
            if item.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(package.extractfile(item).read())
    for record in lock["components"]:
        base = dest / top / record["path"]
        check_component(record, (base / "LICENSE").read_bytes(), (base / record["header"]).read_text())
    return dest / top


ARCHIVES = ("library/libmbedtls.a", "library/libmbedx509.a", "tf-psa-crypto/core/libtfpsacrypto.a")


def build(output, cache, tree, *, local=None):
    src = unpack(cache / "sources/mbedtls-4.1.2/mbedtls-4.1.2.tar.bz2", output / "upstream")
    build_dir = output / "lib"
    libs = [build_dir / name for name in ARCHIVES]
    options = [*FLAGS, "-DQAPLET_PSA_PROVIDER", f"-I{src}/include",
               f"-I{src}/tf-psa-crypto/include", f"-I{src}/tf-psa-crypto/drivers/builtin/include"]
    if local and local.reuse:
        return options, libs
    # ASN.1 and PEM share allocations with X.509. The platform zeroize/free
    # helper handles both TLS and PSA, so all targets need a compatible free.
    allocator = output / "tls-memory.cmake"
    allocator.write_text("""
if(CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
    add_compile_options(-include "${QAPLET_TLS_MEMORY_HEADER}")
    add_compile_definitions(QAPLET_MBEDTLS_ALLOCATOR)
    cmake_language(DEFER CALL target_compile_definitions mbedtls PRIVATE QAPLET_MBEDTLS_CLIENT)
    cmake_language(DEFER CALL target_compile_definitions mbedx509 PRIVATE QAPLET_MBEDTLS_CLIENT)
    cmake_language(DEFER CALL target_compile_definitions utilities PRIVATE QAPLET_MBEDTLS_CLIENT)
endif()
""", encoding="utf-8")
    flags = [*FLAGS, "-ffunction-sections", "-fdata-sections",
             f"-ffile-prefix-map={src}=mbedtls"]
    # Cosmoranlib locates the target ranlib by name. Use this exact tree.
    base = dict(local.environment, TMPDIR=str(output)) if local else os.environ
    env = dict(base, PATH=str(tree / "bin") + os.pathsep + base["PATH"])
    cmake, ninja = (local.tools["cmake"], local.tools["ninja"]) if local else ("cmake", "ninja")
    subprocess.run([cmake, "-G", "Ninja", "-S", src, "-B", build_dir,
                    *([f"-DCMAKE_MAKE_PROGRAM={ninja}"] if local else []),
                    f"-DCMAKE_PROJECT_INCLUDE={allocator.resolve()}",
                    f"-DQAPLET_TLS_MEMORY_HEADER={ROOT / 'src/tls_memory.h'}",
                    f"-DCMAKE_C_COMPILER={tree}/bin/cosmocc",
                    f"-DCMAKE_AR={tree}/bin/cosmoar",
                    f"-DCMAKE_RANLIB={tree}/bin/cosmoranlib",
                    "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
                    "-DCMAKE_BUILD_TYPE=MinSizeRel", "-DCMAKE_C_FLAGS=" + " ".join(flags),
                    "-DENABLE_TESTING=OFF", "-DENABLE_PROGRAMS=OFF", "-DGEN_FILES=OFF",
                    "-DMBEDTLS_FATAL_WARNINGS=OFF", "-DUSE_SHARED_MBEDTLS_LIBRARY=OFF"], check=True, env=env)
    subprocess.run([ninja, "-C", build_dir, "-j6"], check=True, env=env)
    # CMake copies only one architecture to library/. Use the original pair.
    for lib in libs:
        for arch in (lib, lib.parent / ".aarch64" / lib.name):
            if not arch.is_file() or not arch.stat().st_size:
                raise ValueError(f"Missing provider archive: {arch}")
    return options, libs


# The three CMake archives implement two upstream components.
PROVIDERS = {"libmbedtls.a": "mbedtls_ssl_handshake",
             "libmbedx509.a": "mbedtls_x509_crt_parse",
             "libtfpsacrypto.a": "psa_crypto_init"}
SECTION = re.compile(r"\s+(?:\.\S+\s+)?0x[\da-f]+\s+0x([\da-f]+) (.+?)(?:\(([^()]+)\))?$")
SYMBOL = re.compile(r"\s+0x[\da-f]+\s+((?:mbedtls_|psa_|tf_psa_)\w+)$")


def linked_objects(path, image, arch):
    data = path.read_bytes()
    _, marker, layout = data.decode().partition("Linker script and memory map\n")
    target = {"x86_64": "elf64-x86-64", "aarch64": "elf64-littleaarch64"}[arch]
    loads = re.findall(r"^LOAD (.+)$", layout, re.M)
    if (not marker or not re.search(r"^OUTPUT\(.+ " + target + r"\)$", layout, re.M)
            or not any(PurePosixPath(item).name == image + ".o" for item in loads)):
        raise ValueError(f"Missing or mismatched link map: {path.name}")
    for hook in ("qaplet_tls_calloc", "qaplet_provider_free", "qaplet_psa_calloc"):
        if not re.search(r"^\s+0x[0-9a-f]+\s+" + hook + r"$", layout, re.M):
            raise ValueError(f"Missing allocator hook {hook} in {path.name}")
    archives = {}
    for item in loads:
        name = PurePosixPath(item).name
        if name in PROVIDERS:
            if name in archives:
                raise ValueError(f"Duplicate provider input in {path.name}: {name}")
            archives[name] = item
        elif name in {"libmbedcrypto.a", "libcrypto.a", "libssl.a"}:
            raise ValueError(f"Unexpected provider input in {path.name}: {name}")

    # GNU ld also lists archive references and discarded sections above the map.
    # Only count nonempty contributions and attribute definitions to their input.
    objects = {name: set() for name in PROVIDERS}
    symbols = {}
    xz_checks = set()
    owner = None
    for line in layout.splitlines():
        section = SECTION.fullmatch(line)
        if section:
            size, source, member = section.groups()
            owner = None
            if not int(size, 16):
                continue
            name = PurePosixPath(source).name
            if name in PROVIDERS:
                if archives.get(name) != source or not member:
                    raise ValueError(f"Unexpected provider origin in {path.name}: {source}")
                owner = name
                objects[name].add(member)
            elif name == "liblzma.a" and member == "sha256.o" and source in loads:
                # XZ's private integrity check is built and pinned by installer_deps.
                # It cannot satisfy any Mbed TLS/PSA symbol (owner remains None).
                lib = "lib/" + (".aarch64/" if arch == "aarch64" else "") + name
                required = json.loads((ROOT / "toolchains/installer-deps.lock.json").read_bytes())["libraries"][lib]
                if hashlib.sha256(Path(source).read_bytes()).hexdigest() != required:
                    raise ValueError("Unrecognized XZ checksum implementation")
                xz_checks.add(required)
            elif ((member or name) in {"sha256.o", "zeroize.o"}
                  or (name == "runtime.a" and member == "notice.o")
                  or "third_party/mbedtls/" in source):
                raise ValueError(f"Legacy provider in {path.name}: {line.strip()}")
        symbol = SYMBOL.fullmatch(line)
        if symbol:
            if owner is None or symbol[1] in symbols:
                raise ValueError(f"Foreign or duplicate definition in {path.name}: {symbol[1]}")
            symbols[symbol[1]] = owner
    for name, required in PROVIDERS.items():
        if symbols.get(required) != name:
            raise ValueError(f"Missing {required} from {name} in {path.name}")
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "objects": {name: sorted(items) for name, items in objects.items()},
            "xz_checksum_archive_sha256": sorted(xz_checks),
            "provider_symbols_checked": len(symbols),
            "required_symbol_owners": {symbol: symbols[symbol] for symbol in PROVIDERS.values()},
            "duplicate_provider_check": "pass"}

def provider_sources(archive, top, lock, links):
    """Read the compressed release once, matching CMake member names to source units."""
    objects = {(lib, obj) for link in links.values()
               for lib, items in link["objects"].items() for obj in items}
    # CMake retains the source extension in its archive members (sha256.c.o).
    wanted = {obj.removesuffix(".o") for _, obj in objects}
    members = {}
    units = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:bz2") as package:
        for item in package:
            if not item.isfile():
                continue
            src = PurePosixPath(item.name).relative_to(top)
            if src.name in {"LICENSE", "build_info.h"}:
                members[src] = package.extractfile(item).read()
            elif src.name in wanted and src.parts[0] in {"library", "tf-psa-crypto"}:
                if "tests" in src.parts or "framework" in src.parts:
                    continue
                units.setdefault(src.name, []).append(src)
                members[src] = package.extractfile(item).read()

    sources = {}
    for lib, obj in sorted(objects):
        ref = "tf-psa-crypto" if lib == "libtfpsacrypto.a" else "mbedtls"
        directory = "tf-psa-crypto" if ref == "tf-psa-crypto" else "library"
        paths = [src for src in units.get(obj.removesuffix(".o"), []) if src.parts[0] == directory]
        if len(paths) != 1:
            raise ValueError(f"Cannot identify source for {lib}({obj})")
        src = paths[0]
        content = members[src]
        if ("SPDX-License-Identifier: " + lock["license_expression"]).encode() not in content:
            raise ValueError(f"Review source license for {src}")
        sources[f"{lib}({obj})"] = {"component": ref, "path": str(src),
                                    "sha256": hashlib.sha256(content).hexdigest()}
    return sources, members


def inventory(output, maps):
    """Record just the optional M4 dependency delta after both images link."""
    links = {}
    for image in ("app-host", "qaplet"):
        for arch in ("x86_64", "aarch64"):
            path = maps / f"{image}.{arch}.map"
            links[path.name] = linked_objects(path, image, arch)

    lock_bytes = LOCK.read_bytes()
    lock = json.loads(lock_bytes)
    top = lock["archive"].removesuffix(".tar.bz2")
    cache = build_cache(ROOT)
    archive = checked_archive(cache / "sources" / top / lock["archive"], lock)
    files = {LOCK.name: lock_bytes, "sources/" + lock["archive"]: archive}
    components = []
    notice = ["Qaplet optional M4 provider dependencies", "", lock["url"], ""]
    sources, members = provider_sources(archive, top, lock, links)
    names = {".": ("mbedtls", "Mbed TLS"), "tf-psa-crypto": ("tf-psa-crypto", "TF-PSA-Crypto")}
    for record in lock["components"]:
        base = PurePosixPath(record["path"])
        ref, name = names[record["path"]]
        license_data = members[base / "LICENSE"]
        check_component(record, license_data, members[base / record["header"]].decode())
        files[f"licenses/{ref}/LICENSE"] = license_data
        files[f"licenses/{ref}/framework/LICENSE"] = members[base / "framework/LICENSE"]
        notice.extend([f"{name} {record['version']}", "Copyright The Mbed TLS Contributors",
                       lock["license_expression"], f"See licenses/{ref}/LICENSE", ""])
        distribution = {"type": "distribution", "url": lock["url"],
                        "hashes": [{"alg": "SHA-256", "content": lock["sha256"]}]}
        components.append({"type": "library", "bom-ref": ref, "name": name,
                           "version": record["version"],
                           "licenses": [{"expression": lock["license_expression"]}],
                           "externalReferences": [distribution]})

    notice.extend(["The complete source archive includes both framework license texts.",
                   "Copies are under each component's framework directory in licenses/.", ""])
    files["NOTICE"] = "\n".join(notice).encode()
    bom = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
           "metadata": {"properties": [{"name": "qaplet:scope", "value": "optional M4 provider delta"}]},
           "components": components,
           "dependencies": [{"ref": "mbedtls", "dependsOn": ["tf-psa-crypto"]},
                            {"ref": "tf-psa-crypto", "dependsOn": []}]}
    files["sbom.cdx.json"] = (json.dumps(bom, indent=2) + "\n").encode()
    manifest = {"scope": "optional M4 provider delta", "maps": links, "sources": sources,
                "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}}
    files["inventory.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    dest = output / "m4-provider"
    dest.mkdir()
    for name, data in files.items():
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True)
    cache = build_cache(ROOT)
    args = argparse.Namespace(toolchain_cache=cache / "toolchains/cosmocc",
                              timeout=90, compile_timeout=180)
    report = dict(report_id="m4-provider", commands=[], input_reports={}, host=ape.host_facts())
    compiler = ape.verify_inputs(args, report, out, source=False)
    tree = ape.native_toolchain(args, report, out, compiler)
    cflags, libraries = build(out, cache, tree)
    print("compile:", *cflags)
    print("link:", *libraries)
