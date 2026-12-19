# SPDX-License-Identifier: MIT
"""Opt-in Ubuntu build. No downloads and no changes to the SDK input lock."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile

import build_ape as ape
from foundation import ROOT
from workflow_support import workspace

LOCK = ROOT / "toolchains/m4-tls-candidate.lock.json"
FLAGS = ["-DMBEDTLS_THREADING_C", "-DMBEDTLS_THREADING_PTHREAD"]


def unpack(archive, dest):
    lock = json.loads(LOCK.read_bytes())
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size != lock["size_bytes"]:
        raise ValueError("Missing or mismatched complete Mbed TLS source archive")
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != lock["sha256"]:
        raise ValueError("Mbed TLS source digest mismatch")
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
        if hashlib.sha256((base / "LICENSE").read_bytes()).hexdigest() != record["license_sha256"]:
            raise ValueError("Mismatched upstream license")
        header = (base / record["header"]).read_text()
        version = re.search(r'^#define\s+' + record["macro"] + r'\s+"([^"]+)"', header, re.M)
        if not version or version[1] != record["version"]:
            raise ValueError("Mismatched upstream version")
    return dest / top


def build(output, cache, tree):
    src = unpack(cache / "sources/mbedtls-4.1.2/mbedtls-4.1.2.tar.bz2", output / "upstream")
    build_dir = output / "lib"
    flags = [*FLAGS, "-ffunction-sections", "-fdata-sections",
             f"-ffile-prefix-map={src}=mbedtls"]
    subprocess.run(["cmake", "-G", "Ninja", "-S", src, "-B", build_dir,
                    f"-DCMAKE_C_COMPILER={tree}/bin/cosmocc",
                    f"-DCMAKE_AR={tree}/bin/cosmoar",
                    f"-DCMAKE_RANLIB={tree}/bin/cosmoranlib",
                    "-DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY",
                    "-DCMAKE_BUILD_TYPE=MinSizeRel", "-DCMAKE_C_FLAGS=" + " ".join(flags),
                    "-DENABLE_TESTING=OFF", "-DENABLE_PROGRAMS=OFF", "-DGEN_FILES=OFF",
                    "-DMBEDTLS_FATAL_WARNINGS=OFF", "-DUSE_SHARED_MBEDTLS_LIBRARY=OFF"], check=True)
    subprocess.run(["ninja", "-C", build_dir, "-j6"], check=True)
    # CMake copies only one architecture to library/. Use the original pair.
    libs = [build_dir / "library/libmbedtls.a", build_dir / "library/libmbedx509.a",
            build_dir / "tf-psa-crypto/core/libtfpsacrypto.a"]
    for lib in libs:
        for arch in (lib, lib.parent / ".aarch64" / lib.name):
            if not arch.is_file() or not arch.stat().st_size:
                raise ValueError(f"Missing provider archive: {arch}")
    return [*FLAGS, "-DQAPLET_PSA_PROVIDER", f"-I{src}/include",
            f"-I{src}/tf-psa-crypto/include", f"-I{src}/tf-psa-crypto/drivers/builtin/include"], libs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", "--output", type=Path, required=True)
    out = parser.parse_args().output.resolve()
    out.mkdir(parents=True)
    cache = Path(workspace(ROOT)["cache_root"])
    args = argparse.Namespace(toolchain_cache=cache / "toolchains/cosmocc",
                              timeout=90, compile_timeout=180)
    report = dict(report_id="m4-provider", commands=[], input_reports={}, host=ape.host_facts())
    compiler = ape.verify_inputs(args, report, out, source=False)
    tree = ape.native_toolchain(args, report, out, compiler)
    cflags, libraries = build(out, cache, tree)
    print("compile:", *cflags)
    print("link:", *libraries)
