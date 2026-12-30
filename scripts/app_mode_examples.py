# SPDX-License-Identifier: MIT
"""Build the Orbit and Tide examples with the opt-in experimental CLI on Ubuntu."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import plistlib
import shutil
from struct import pack
import subprocess
import sys
import tempfile
import zipfile

from app_brand import VERSIONS, app_id, brand, icon, require, staged
from qjb_offsets import measure
from qjb_preview import gui_subsystem_offset
from qjb_zip import MAX_ARCHIVE

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "Orbit": ("One thing at a time", "Set aside twenty minutes for uninterrupted work.", "20:00"),
    "Tide": ("Take a minute", "Four seconds in, six seconds out. Follow the timer at your own pace.", "01:00")
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def builder_inputs(directory):
    """Use the same template as compile, including with a one-file tool delivery."""
    tool = (directory / "qaplet-one.com").read_bytes()
    with zipfile.ZipFile(io.BytesIO(tool)) as archive:
        hosts = [entry for entry in archive.infolist() if entry.filename == "qaplet/app-host.com"]
        require(len(hosts) == 1 and hosts[0].file_size <= MAX_ARCHIVE, "expected one embedded host")
        host = archive.read(hosts[0])
    gui_subsystem_offset(host)
    sibling = directory / "app-host.com"
    if sibling.exists():
        require(sibling.stat().st_size == len(host) and sibling.read_bytes() == host,
                "app-host.com differs from the embedded host")
    return tool, host


def source_digests(app):
    return {"app/" + path.relative_to(app).as_posix(): digest(path)
            for path in sorted(app.rglob("*")) if path.is_file()}


def prepare(app, name):
    shutil.copytree(ROOT / "examples/app-modes/app", app)
    heading, caption, clock = EXAMPLES[name]
    page = app / "index.html"
    source = page.read_text(encoding="utf-8")
    page.write_text(source.replace("@NAME@", name).replace("@PURPOSE@", heading)
                    .replace("@CLOCK@", clock).replace("@CAPTION@", caption), encoding="utf-8")
    (app / "title.txt").write_text(name, encoding="ascii")
    (app / "mark.png").write_bytes(icon(name))


def metadata_files(name):
    # Examples only. No automatic installation or desktop changes.
    version = ".".join(map(str, VERSIONS[name][:3]))
    png = icon(name, 128)
    desktop = (
        f"[Desktop Entry]\nType=Application\nName={name}\nTerminal=false\n"
        f'Exec=/bin/bash "@DIR@/{name}.exe"\nPath=@DIR@\nIcon=@DIR@/{name}.png\n'
    ).encode("utf-8")
    info = dict(CFBundleIdentifier=app_id(name), CFBundleExecutable=name,
                CFBundleName=name, CFBundlePackageType="APPL", CFBundleIconFile=name,
                CFBundleVersion=version, CFBundleShortVersionString=version)
    return {
        f"{name}.png": png,
        f"{name}.desktop.in": desktop,
        "mac-template/Info.plist": plistlib.dumps(info),
        f"mac-template/{name}.icns": pack(">4sI4sI", b"icns", len(png)+16, b"ic07", len(png)+8)+png,
    }


def metadata(dest, name):
    for relative, data in metadata_files(name).items():
        path = dest / relative
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)


def build(tool_dir, target):
    require(sys.platform == "linux", "produce on Ubuntu")
    with staged(target) as pending:
        build_into(tool_dir, pending)


def build_into(tool_dir, target):
    tool = tool_dir.resolve() / "qaplet-one.com"
    command, host = builder_inputs(tool_dir)
    target.mkdir()
    records = {"tool": hashlib.sha256(command).hexdigest(), "host": hashlib.sha256(host).hexdigest(),
               "apps": {}}
    subsystem = gui_subsystem_offset(host)

    def run(*args, expected=0, diagnostic=None):
        p = subprocess.run(["bash", tool, *args], capture_output=True, timeout=30)
        require(p.returncode == expected, f"{args} -> {p.returncode} {p.stderr[:256]!r}")
        if expected == 2:
            require(not p.stdout and p.stderr.splitlines() == [b"qaplet: INVALID_ARGUMENT"],
                    f"Expected one usage diagnostic for {args}")
        elif diagnostic is not None:
            require(not p.stdout and diagnostic in p.stderr, f"wrong diagnostic for {args}")
        return p.stdout

    service = target / "service"
    shutil.copytree(ROOT / "examples/app-modes/service", service / "app")
    package, worker = service / "pulse.qjb", service / "pulse.com"
    run("pack", service / "app", "-o", package)
    run("verify", package, "--portable")
    run("compile", package, "--mode", "service", "-o", worker)
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        plain = Path(tmp) / "plain.com"
        run("compile", service / "app", "-o", plain)
        require(digest(plain) == digest(worker), "service must retain foreground CLI semantics")
    records["service"] = dict(sha256=digest(worker), qjb=digest(package),
                              sources=source_digests(service / "app"), offsets=measure(worker, package))
    for name in EXAMPLES:
        dest = target / name
        dest.mkdir()
        app = dest / "app"
        prepare(app, name)
        metadata(dest, name)
        qjb = dest / f"{name}.qjb"
        cli = dest / f"{name}-cli.com"
        final = dest / f"{name}.exe"
        run("pack", app, "-o", qjb)
        description = run("inspect", qjb, "--json")
        (dest / "inspect.json").write_bytes(description)
        run("verify", qjb, "--portable")
        check = run("run", qjb, "--", "--check")
        require(json.loads(check) == {"name": name, "iconBytes": len(icon(name))}, "resource read")
        run("compile", qjb, "--mode", "cli", "-o", cli)
        with tempfile.TemporaryDirectory(dir=target) as tmp:
            plain = Path(tmp) / "plain.com"
            gui = Path(tmp) / "gui.exe"
            repeat = Path(tmp) / "repeat.exe"
            run("compile", qjb, "-o", plain)
            require(digest(plain) == digest(cli), "CLI default changed")
            run("compile", qjb, "--mode", "gui", "-o", gui)
            run("compile", qjb, "--mode", "gui", "-o", repeat)
            require(digest(gui) == digest(repeat), "GUI output changed")
            expected_gui = bytearray(cli.read_bytes())
            require(expected_gui[subsystem:subsystem+2] == b"\x03\x00", "expected console subsystem")
            expected_gui[subsystem] = 2
            require(gui.read_bytes() == expected_gui, "unexpected mode delta")
            result = brand(gui, host, name, final)
            again = brand(repeat, host, name, Path(tmp) / "second.exe")
            require(result == again, "resource output changed")
            reference = measure(cli, qjb)
            require(reference == measure(gui, qjb) == measure(final, qjb), "QJB member shift")
            result.update(cli=digest(cli), gui=digest(gui), mode_delta=[(subsystem, 3, 2)], offsets=reference)
            for image in [cli, gui, final]:
                require(subprocess.check_output(["bash", image, "--check"], timeout=12) == check,
                        "embedded application differs")
            negative = Path(tmp) / "bad.com"
            for options in (["--mode", "serve"], ["--mode", "scm"],
                            ["--mode", "gui", "--mode", "gui"]):
                run("compile", qjb, *options, "-o", negative, expected=2, diagnostic=b"INVALID_ARGUMENT")
                require(not negative.exists(), "unexpected output")
            run("pack", app, "--mode", "gui", "-o", negative, expected=2, diagnostic=b"INVALID_ARGUMENT")
            require(not negative.exists(), "unexpected pack output")
            run("compile", qjb, "--mode", "gui", "-o", cli, expected=1, diagnostic=b"Cannot publish application")
            require(digest(cli) == result["cli"], "target overwritten")
            result.update(repeat=True, reject=5, embedded_checks=3, sources=source_digests(app),
                          inspect=digest(dest / "inspect.json"))
            records["apps"][name] = result
    require(digest(tool) == records["tool"], "builder changed during build")
    (target / "build.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool_dir", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.tool_dir, args.target)
