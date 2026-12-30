# SPDX-License-Identifier: MIT
"""Opt-in Ubuntu development builds. Only trust a digest from your own seed."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from build_ape import SOURCES, run
from foundation import ROOT, sha256
from workflow_support import guard_evidence_outputs


def validate(cache, choice, outputs):
    if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise ValueError("Local dependency reuse is unavailable in CI")
    if choice != "seed" and not re.fullmatch("[0-9a-f]{64}", choice):
        raise ValueError("--local-deps requires seed or the SHA-256 from a trusted local seed")
    root = cache / "local-deps"
    if root.resolve() != root or root.is_symlink():
        raise ValueError("Expected a physical local dependency directory")
    guard_evidence_outputs(outputs, [], [root])
    if any(root.is_relative_to(path.resolve()) or (path.is_file() and path.stat().st_nlink != 1)
           for path in outputs):
        raise ValueError("Local dependency cache and build outputs must be separate")
    return root


def _plain(path):
    if (path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1
            or not path.stat().st_size):
        raise ValueError(f"Missing or aliased local dependency: {path}")


def _host_tool(cache, name):
    selected = shutil.which(name)
    if selected:
        tool = Path(selected).resolve(strict=True)
        if tool.is_relative_to(cache / "host") or tool == Path("/usr/bin") / name:
            return tool
    raise ValueError(f"Expected {name} on PATH under .cache/host or /usr/bin")


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _dual(paths):
    return [target for path in paths for target in (path, path.parent / ".aarch64" / path.name)]


class LocalDeps:
    """Only copy known outputs. Never take paths or compiler arguments from a manifest."""

    def __init__(self, cache, choice, work, report, profile):
        self.root = validate(cache, choice, [work])
        self.work = work
        self.reuse = choice != "seed"
        self.choice = choice
        self.paths = _dual(Path(name).with_suffix(".o") for name in SOURCES)
        scripts = ["local_deps", "build_ape", "quickjs_source", "native_toolchain", "nightly_toolchain",
                   "foundation", "input_lock", "product_workspace", profile["builder"]]
        self.recipe = [ROOT / "scripts" / (name + ".py") for name in scripts]
        if profile.get("m4"):
            import m4_provider
            self.tools = {name: _host_tool(cache, name) for name in ("cmake", "ninja")}
            profile = dict(profile, host_tools={name: str(tool) for name, tool in self.tools.items()})
            self.recipe.extend([Path(m4_provider.__file__), m4_provider.LOCK, ROOT / "src/tls_memory.h",
                                *self.tools.values()])
            self.paths += _dual(Path("lib") / name for name in m4_provider.ARCHIVES)
        if profile.get("installer"):
            import installer_deps
            self.recipe.extend([Path(installer_deps.__file__), installer_deps.LOCK])
            self.paths += _dual(Path("installer/lib") / name for name in ("libarchive.a", "liblzma.a"))
        native = report["native_toolchain"]
        # Keep Qaplet headers, profile macros and caller flags out of the QuickJS include graph.
        source = Path(report["source"]["path"])
        self.flags = ["-Os", "-fwrapv", "-D_GNU_SOURCE",
                      '-DCONFIG_VERSION="' + (source / "VERSION").read_text().strip() + '"',
                      "-I" + str(source), f"-ffile-prefix-map={source}=quickjs"]
        self.environment = dict(PATH="/usr/bin:/bin", SOURCE_DATE_EPOCH="0", LC_ALL="C", TZ="UTC")
        self.inputs = dict(checkout=str(ROOT), profile=profile, source=report["source"],
                           input_lock=report["input_lock"], quickjs_flags=self.flags,
                           environment=self.environment, recipe=self._recipe(),
                           compiler={key: native[key] for key in ("tree", "source_archive_sha256",
                                     "recipe", "helper_set_sha256", "layout_sha256")})
        if self.reuse:
            # Verify the pinned receipt and reconstructed identity before accepting any object.
            directory = self.root / choice
            receipt = directory / "manifest.json"
            _plain(receipt)
            raw = receipt.read_bytes()
            if _digest(raw) != choice or raw != self._manifest(directory):
                raise ValueError("Local dependency digest, inputs or outputs differ")
            self._copy(directory, work)
            if raw != self._manifest(work):
                raise ValueError("Local dependencies changed during copy")

    def quickjs(self, report, logs, label, path, obj, timeout):
        if not self.reuse:
            compiler = Path(self.inputs["compiler"]["tree"]) / "bin/cosmocc"
            run(report, logs, label, [compiler, *self.flags, "-c", path, "-o", obj],
                timeout, self.work, dict(self.environment, TMPDIR=str(self.work)))

    def _recipe(self):
        return {str(path): sha256(path) for path in self.recipe}

    def _manifest(self, directory):
        files = {}
        for name in self.paths:
            path = directory / name
            _plain(path)
            files[str(name)] = dict(size=path.stat().st_size, sha256=sha256(path))
        return (json.dumps(dict(inputs=self.inputs, files=files), sort_keys=True, indent=2) + "\n").encode()

    def _copy(self, source, dest):
        for name in self.paths:
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.resolve() != target:
                raise ValueError("Local dependency target must stay in its own workspace")
            with (source / name).open("rb") as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)

    def finish(self):
        if self._recipe() != self.inputs["recipe"]:
            raise ValueError("Local dependency recipe changed during build")
        raw = self._manifest(self.work)
        key = _digest(raw)
        target = self.root / key
        if self.reuse and key != self.choice:
            raise ValueError("Restored local dependencies changed during build")
        if not self.reuse and not target.exists():
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                stage = Path(tmp) / "seed"
                self._copy(self.work, stage)
                if self._manifest(stage) != raw:
                    raise ValueError("Local dependencies changed during publication")
                (stage / "manifest.json").write_bytes(raw)
                stage.rename(target)
        receipt = target / "manifest.json"
        _plain(receipt)
        if receipt.read_bytes() != raw or self._manifest(target) != raw:
            raise ValueError("Local dependency cache changed")
        print("Local dependency SHA-256:", key)
        return dict(mode="reuse" if self.reuse else "seed", sha256=key, path=str(receipt),
                    release_ready=False, **json.loads(raw))

    def installer(self, cache, prefix):
        """Restore only locked archives. Recreate headers from verified upstream sources."""
        import installer_deps as deps
        if not self.reuse:
            return deps.prepare(cache, prefix)
        lock = json.loads(deps.LOCK.read_bytes())
        if (lock["schema"] != "qaplet.installer-deps.v1"
                or lock["cosmocc_lock_sha256"] != sha256(ROOT / "toolchains/cosmocc.lock.json")):
            raise ValueError("Installer requires pinned Cosmocc")
        libs = {str(p.relative_to(prefix)): sha256(p) for p in (prefix / "lib").rglob("*.a")}
        if len(libs) != 4 or libs != lock["libraries"]:
            raise ValueError("Installer archives differ from lock")
        archive = deps.unpack(cache, prefix, "libarchive", lock["libarchive"]) / "libarchive"
        xz = deps.unpack(cache, prefix, "xz", lock["xz"]) / "src/liblzma"
        deps.configure(prefix, archive, xz)
        recipe = dict(script=sha256(Path(deps.__file__)), lock=sha256(deps.LOCK))
        headers = {str(p.relative_to(prefix)): sha256(p) for p in sorted((prefix / "include").rglob("*"))
                   if p.is_file()}
        return dict(recipe_sha256=_digest(json.dumps(recipe, sort_keys=True).encode()),
                    inputs=recipe, files={**headers, **libs})
