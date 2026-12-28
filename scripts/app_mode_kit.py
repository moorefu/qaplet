# SPDX-License-Identifier: MIT
"""Assemble the private app mode examples on Ubuntu, with no network access."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import zipfile

from app_brand import brand, require, staged
from app_mode_examples import EXAMPLES, ROOT, builder_inputs, metadata_files
from qjb_preview import gui_subsystem_offset

# The existing alpha archive supplies only license texts for this same baseline.
LICENSE_SOURCE = "ddce58892d62165143fbac391a315ae4e3b9b3d75d0a348f007e323f75d6aaa0"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_sources(files, folder, package, expected):
    # Check the bytes already staged for the ZIP. A valid binary and QJB
    # alone do not establish that the bundled editable sources match them.
    prefix = folder + "/"
    sources = {path[len(prefix):]: data for path, data in files.items()
               if path.startswith(prefix + "app/")}
    require({path: sha(data) for path, data in sources.items()} == expected,
            f"{folder} source digest mismatch")
    with zipfile.ZipFile(io.BytesIO(files[prefix + package])) as qjb:
        members = [path for path in qjb.namelist() if path.startswith("app/")]
        require(sorted(members) == sorted(sources), f"{folder} QJB source inventory")
        for path, data in sources.items():
            require(qjb.getinfo(path).file_size == len(data) and qjb.read(path) == data,
                    f"{folder} QJB source mismatch: {path}")


def verify_foreground(image, prefix, package):
    require(image.startswith(prefix), "unexpected foreground host")
    with zipfile.ZipFile(io.BytesIO(image)) as exe:
        entries = [entry for entry in exe.infolist() if entry.filename == "qaplet/app.qjb"]
        require(len(entries) == 1 and entries[0].header_offset == len(prefix) and
                entries[0].file_size == len(package) and exe.read(entries[0]) == package,
                "executable and standalone QJB differ")


def verify_identity(files, name, host, record):
    # Reproduce the branded executable from the checked CLI and the exact
    # embedded template. Independent hashes alone can bind mismatched files.
    image = bytearray(files[f"{name}/{name}-cli.com"])
    image[gui_subsystem_offset(host)] = 2
    require(sha(image) == record["gui"], f"{name} GUI mode mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        gui, branded = Path(tmp) / "gui.exe", Path(tmp) / "branded.exe"
        gui.write_bytes(image)
        actual = brand(gui, host, name, branded)
        require(all(record[key] == value for key, value in actual.items()) and
                branded.read_bytes() == files[f"{name}/{name}.exe"], f"{name} identity mismatch")
    require(sha(files[f"{name}/app/mark.png"]) == actual["icon_sha256"], f"{name} icon mismatch")


def assemble(tools, examples, licenses, output):
    require(sys.platform == "linux", "produce on Ubuntu")
    assets = ROOT / "examples/app-modes"
    tool, host = builder_inputs(tools)
    with zipfile.ZipFile(io.BytesIO(host)) as archive:
        prefix = host[:archive.start_dir]
    files = {"qaplet-one.com": tool,
             "build.json": (examples / "build.json").read_bytes(),
             "LICENSE": (ROOT / "LICENSE").read_bytes(),
             "ADR-0025.md": (ROOT / "docs/adr/0025-application-modes.md").read_bytes()}
    record = json.loads(files["build.json"])
    require(sha(tool) == record["tool"] and sha(host) == record["host"], "tool mismatch")
    for leaf in ("README.md", "shortcuts.ps1", "WindowsIdentity.cs",
                 "supervisors/pulse.service.in", "supervisors/org.qaplet.sample.Pulse.plist.in"):
        files[leaf] = (assets / leaf).read_bytes()
    for leaf in ("app/main.mjs", "pulse.com", "pulse.qjb"):
        files[f"service/{leaf}"] = (examples / "service" / leaf).read_bytes()
    for suffix, field in (("com", "sha256"), ("qjb", "qjb")):
        require(sha(files["service/pulse." + suffix]) == record["service"][field], "service mismatch")
    verify_foreground(files["service/pulse.com"], prefix, files["service/pulse.qjb"])
    verify_sources(files, "service", "pulse.qjb", record["service"]["sources"])
    for name in EXAMPLES:
        row = record["apps"][name]
        for leaf in ("app/index.html", "app/main.mjs", "app/mark.png", "app/start.js",
                     "app/styles.css", "app/title.txt", "inspect.json",
                     name+".exe", name+"-cli.com", name+".qjb"):
            files[f"{name}/{leaf}"] = (examples / name / leaf).read_bytes()
        for leaf, expected in metadata_files(name).items():
            data = (examples / name / leaf).read_bytes()
            require(data == expected, f"{name} desktop metadata mismatch: {leaf}")
            files[f"{name}/{leaf}"] = data
        require(sha(files[f"{name}/inspect.json"]) == row["inspect"], f"{name} inspection mismatch")
        for suffix, digest in ((".exe", row["sha256"]), ("-cli.com", row["cli"]),
                               (".qjb", row["package"]["packageSha256"])):
            require(sha(files[f"{name}/{name}{suffix}"]) == digest, f"{name} app mismatch")
        verify_foreground(files[f"{name}/{name}-cli.com"], prefix, files[f"{name}/{name}.qjb"])
        verify_identity(files, name, host, row)
        verify_sources(files, name, name + ".qjb", row["sources"])
    archive = licenses.read_bytes()
    require(sha(archive) == LICENSE_SOURCE, "unexpected license source")
    with zipfile.ZipFile(io.BytesIO(archive)) as reference:
        for key in reference.namelist():
            if key.startswith("licenses/") and "/npm" not in key and "/." not in key and not key.endswith("/"):
                files[key] = reference.read(key)
    files["SHA256SUMS"] = "".join(f"{sha(files[k])}  {k}\n" for k in sorted(files)).encode()
    with staged(output) as pending:
        with zipfile.ZipFile(pending, "x") as bundle:
            for key in sorted(files):
                member = zipfile.ZipInfo(key)
                member.create_system = 3
                mode = 0o755 if key.endswith((".com", ".exe")) else 0o644
                member.external_attr = (mode | stat.S_IFREG) << 16
                bundle.writestr(member, files[key], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(pending) as check:
            require(check.namelist() == sorted(files), "archive inventory")
            require(all(check.read(key) == files[key] for key in files), "archive round trip")
    print(f"{sha(output.read_bytes())}  {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("tools", "examples", "licenses", "output"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    assemble(args.tools, args.examples, args.licenses, args.output)
