# SPDX-License-Identifier: MIT
"""Build a locked app on Ubuntu and compare its exact members before offline replay."""
import json
from pathlib import Path
import platform
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m43/npm"))
from run import LOCK, digest, execute, save


def read(path):
    return json.loads(path.read_bytes())


def application(args, source, name, provenance):
    bundle, app = args.kit / f"{name}.qjb", args.kit / f"{name}.com"
    manifest = args.kit / "identity.json"
    supplied = digest(args.tool)
    if supplied != getattr(args, 'tool_sha256', supplied):
        raise ValueError('Unexpected CLI before packaging')

    def stage(name, *argv):
        proc = execute(args.out, name, args.out, [args.tool, name, *argv])
        if proc.returncode != 0:
            raise RuntimeError(f"{name} failed: {proc.stderr[:500]!r}")

    if args.build:
        if sys.platform != "linux" or platform.freedesktop_os_release()["ID"] != "ubuntu":
            raise ValueError("Package only on Ubuntu")
        args.kit.mkdir(parents=True)
        stage("pack", "source", "-o", bundle)
    else:
        expected = read(manifest)
        for key, path in (("cli", args.tool), ("qjb", bundle), ("ape", app)):
            if digest(path) != expected[key]:
                raise ValueError(f"Ubuntu kit mismatch: {key}")
    stage("inspect", bundle, "--json")
    info = read(args.out / "inspect.stdout")
    if info["integrity"] != "verified" or info["manifest"]["entry"] != "app/main.mjs":
        raise ValueError("Unexpected QJB integrity or entry")
    stage("verify", bundle, "--portable")
    files = {"app/" + path.relative_to(source).as_posix(): path
             for path in source.rglob("*") if path.is_file()}
    with ZipFile(bundle) as archive:
        members = [p for p in archive.namelist() if p.startswith("app/")]
        if sorted(members) != sorted(files):
            raise ValueError("Packaged file list differs from source")
        for name, path in files.items():
            if archive.read(name) != path.read_bytes():
                raise ValueError("Packaged bytes differ for " + name)
    if args.build:
        stage("compile", bundle, "-o", app)
    identity = dict(cli=digest(args.tool), qjb=digest(bundle), ape=digest(app),
                    packager=digest(Path(__file__)), npm_lock=digest(LOCK),
                    source_files=len(files), **provenance)
    if identity["cli"] != supplied:
        raise ValueError("CLI changed during packaging")
    if args.build:
        save(manifest, identity)
    if identity != read(manifest):
        raise ValueError("Ubuntu kit identity mismatch")
    return bundle, app, identity
