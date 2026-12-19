#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Explicit Ubuntu-only offline build of the optional installer libraries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

import build_ape as ape
from foundation import ROOT, sha256

LOCK = ROOT / "toolchains/installer-deps.lock.json"

# Static subset of the upstream archive_static target. No disk extraction,
# filter programs, implicit format registration or built-in XZ filter.
ARCHIVE = """
acl check_magic crc32 cryptor entry entry_copy_stat entry_sparse entry_stat
entry_strmode entry_xattr hmac options ppmd8 random rb read read_add_passphrase
read_open_fd read_open_file read_open_filename read_open_memory read_set_options
read_support_filter_gzip read_support_filter_none read_support_format_tar
read_support_format_zip string string_sprintf time util version_details virtual
write write_add_filter_gzip write_add_filter_none write_open_memory
write_set_format write_set_format_pax write_set_format_ustar write_set_format_zip write_set_options
write_set_passphrase
""".split()

ARCHIVE_ALLOCATORS = ("malloc", "calloc", "realloc", "free", "strdup")
ARCHIVE_ZLIB = ("inflateInit2", "deflateInit2")

# Fixed LP64 Cosmopolitan target, independent of the host's headers and tools.
ARCHIVE_HAVE = """
INT16_T INT32_T INT64_T INTMAX_T UINT8_T UINT16_T UINT32_T UINT64_T UINTMAX_T
ARC4RANDOM_BUF CTIME_R CTYPE_H DECL_INT32_MAX DECL_INT32_MIN DECL_INT64_MAX
DECL_INT64_MIN DECL_INTMAX_MAX DECL_INTMAX_MIN DECL_SIZE_MAX DECL_SSIZE_MAX
DECL_STRERROR_R DECL_UINT32_MAX DECL_UINT64_MAX DECL_UINTMAX_MAX EFTYPE EILSEQ
ERRNO_H EXPLICIT_BZERO FCNTL FCNTL_H FSEEKO FSTAT GETPID GETTIMEOFDAY GMTIME_R
INTTYPES_H LANGINFO_H LIBZ LIMITS_H LOCALE_H LOCALTIME_R LSTAT MBRTOWC MEMMOVE
MKSTEMP NL_LANGINFO PATHS_H PTHREAD_H SETLOCALE STDARG_H STDCKDINT_H STDINT_H
STDIO_H STDLIB_H STRCHR STRNLEN STRDUP STRERROR STRERROR_R STRFTIME STRINGS_H
STRING_H STRRCHR STRUCT_STAT_ST_BIRTHTIME STRUCT_STAT_ST_BLKSIZE
STRUCT_STAT_ST_FLAGS STRUCT_STAT_ST_MTIM_TV_NSEC STRUCT_TM_TM_GMTOFF SYSCONF
SYS_CDEFS_H SYS_IOCTL_H SYS_PARAM_H SYS_STAT_H SYS_SYSMACROS_H SYS_TIME_H
SYS_TYPES_H TIMEGM TIME_H TZSET UNISTD_H WCHAR_H WCHAR_T WCRTOMB WCSCMP WCSCPY
WCSLEN WCTOMB WCTYPE_H WMEMCMP WMEMCPY WMEMMOVE ZLIB_H
""".split()

# liblzma without threads, BCJ, Delta, platform intrinsics or command line tools.
LZMA = {
    "../common": "tuklib_cgroup tuklib_physmem",
    "check": "check crc32_fast crc64_fast sha256",
    "common": """
        alone_decoder alone_encoder auto_decoder block_buffer_decoder block_buffer_encoder
        block_decoder block_encoder block_header_decoder block_header_encoder block_util
        common easy_buffer_encoder easy_decoder_memusage easy_encoder easy_encoder_memusage
        easy_preset file_info filter_buffer_decoder filter_buffer_encoder filter_common
        filter_decoder filter_encoder filter_flags_decoder filter_flags_encoder
        hardware_physmem index index_decoder index_encoder index_hash stream_buffer_decoder
        stream_buffer_encoder stream_decoder stream_encoder stream_flags_common
        stream_flags_decoder stream_flags_encoder string_conversion vli_decoder vli_encoder vli_size
    """,
    "lz": "lz_decoder lz_encoder lz_encoder_mf",
    "lzma": """
        fastpos_table lzma2_decoder lzma2_encoder lzma_decoder lzma_encoder
        lzma_encoder_optimum_fast lzma_encoder_optimum_normal lzma_encoder_presets
    """,
    "rangecoder": "price_table",
}
LZMA_HAVE = """
CHECK_CRC32 CHECK_CRC64 CHECK_SHA256 DECODERS DECODER_LZMA1 DECODER_LZMA2
ENCODERS ENCODER_LZMA1 ENCODER_LZMA2 INTTYPES_H MF_BT2 MF_BT3 MF_BT4 MF_HC3
MF_HC4 STDBOOL_H STDINT_H _BOOL __BUILTIN_ASSUME_ALIGNED __BUILTIN_BSWAPXX
""".split()


def unpack(cache, work, name, spec):
    root = name + "-" + spec["version"]
    path = cache / "sources" / root / (root + ".tar.gz")
    with path.open("rb") as stream:
        data = stream.read(spec["size_bytes"] + 1)
    if len(data) != spec["size_bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError(f"Installer source mismatch: {path}")
    # Consume the exact verified bytes. Do not install archive links or modes.
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            if member.isfile():
                path = Path(member.name)
                if not path.is_relative_to(root) or ".." in path.parts:
                    raise ValueError(member.name)
                dest = work / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as source, dest.open("xb") as target:
                    shutil.copyfileobj(source, target)
    return Path(root)


def configure(work, archive, xz):
    # Keep the common writer error helper, but prune the format registry so
    # static consumers need no symbols from unrelated writers, even without GC.
    registry = work / archive / "archive_write_set_format.c"
    text = registry.read_text()
    start = text.index("\t{ ARCHIVE_FORMAT_7ZIP,")
    end = text.index("\t{ 0,", start)
    text = text[:start] + "".join(
        f"\t{{ ARCHIVE_FORMAT_{code}, archive_write_set_format_{setter} }},\n"
        for code, setter in (("TAR", "pax_restricted"), ("TAR_USTAR", "ustar"),
                             ("TAR_PAX_INTERCHANGE", "pax"), ("TAR_PAX_RESTRICTED", "pax_restricted"),
                             ("ZIP", "zip"))) + text[end:]
    registry.write_text(text)

    include = work / "include"
    include.mkdir()
    for header in ("archive.h", "archive_entry.h"):
        shutil.copyfile(work / archive / header, include / header)
    api = work / xz / "api"
    shutil.copyfile(api / "lzma.h", include / "lzma.h")
    shutil.copytree(api / "lzma", include / "lzma", ignore=shutil.ignore_patterns("Makefile*"))

    # Cosmopolitan defines the public names as macros. Redirect only after
    # reading its declarations, and only in libarchive's private include path.
    (work / "zlib.h").write_text(
        '#pragma once\n#include "third_party/zlib/zlib.h"\n' +
        "".join(f"#undef {fn}\n#define {fn} qaplet_archive_{fn}\n" for fn in ARCHIVE_ZLIB) +
        "int inflateInit2(z_streamp, int);\n"
        "int deflateInit2(z_streamp, int, int, int, int, int);\n")
    (work / "config.h").write_text(
        "".join(f"#define HAVE_{item} 1\n" for item in ARCHIVE_HAVE) +
        "#define MAJOR_IN_SYSMACROS 1\n#define SIZEOF_WCHAR_T 4\n"
        "#define SIZEOF_SHORT 2\n#define SIZEOF_INT 4\n#define SIZEOF_LONG 8\n"
        "#define SIZEOF_LONG_LONG 8\n#define ICONV_CONST\n")
    (work / "xz.h").write_text(
        "".join(f"#define HAVE_{item} 1\n" for item in LZMA_HAVE) +
        '#define PACKAGE_NAME "XZ Utils"\n#define HAVE_VISIBILITY 0\n'
        '#define TUKLIB_SYMBOL_PREFIX lzma_\n#define TUKLIB_PHYSMEM_SYSCONF 1\n')


def compile_library(work, tools, name, sources, flags, jobs):
    env = dict(PATH="/usr/bin:/bin", TMPDIR=str(work), LC_ALL="C", TZ="UTC", SOURCE_DATE_EPOCH="0")

    def run(*args):
        subprocess.run(args, cwd=work, env=env, check=True, timeout=120)

    def compile_one(source):
        obj = source.with_suffix(".o").name
        run(tools / "cosmocc", "-Os", "-std=gnu11", "-DNDEBUG", "-D_COSMO_SOURCE",
            "-ffunction-sections", "-fdata-sections", "-Werror=implicit-function-declaration",
            *flags, "-c", source, "-o", obj)
        return obj

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        objects = list(pool.map(compile_one, sources))
    run(tools / "cosmoar", "rcsD", f"lib/{name}.a", *objects)


def check_archive_hooks(work, tools):
    required = {"qaplet_archive_" + fn for fn in ARCHIVE_ALLOCATORS + ARCHIVE_ZLIB}
    bypass = set(ARCHIVE_ALLOCATORS + ARCHIVE_ZLIB) | {
        "strndup", "wcsdup", "reallocarray", "aligned_alloc", "posix_memalign",
        "_Cz_inflateInit2", "_Cz_deflateInit2", "_Cz_inflateInit", "_Cz_deflateInit",
    }
    for arch, directory in (("x86_64", "lib"), ("aarch64", "lib/.aarch64")):
        output = subprocess.check_output(
            [tools / f"{arch}-linux-cosmo-nm", "-u", work / directory / "libarchive.a"],
            text=True, timeout=30)
        symbols = {line.split()[-1] for line in output.splitlines() if line.strip()}
        if required - symbols or bypass & symbols:
            raise ValueError(f"{arch} libarchive missing {required - symbols}, bypass {bypass & symbols}")


def prepare(cache: Path, output: Path, *, jobs=6):
    """Create a fresh prefix. Consumers use include/ and lib/ after successful return."""
    if not 1 <= jobs <= 32:
        raise ValueError("jobs must be in 1..32")
    cache, output = cache.resolve(), output.resolve()
    raw = LOCK.read_bytes()
    lock = json.loads(raw)
    if (lock["schema"] != "qaplet.installer-deps.v1" or
            lock["cosmocc_lock_sha256"] != sha256(ROOT / "toolchains/cosmocc.lock.json")):
        raise ValueError("Installer profile requires its pinned Cosmocc lock")
    recipe = {"script": sha256(Path(__file__)), "lock": hashlib.sha256(raw).hexdigest()}
    recipe_id = hashlib.sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()
    logs = output / "logs"
    output.mkdir(parents=True, exist_ok=False)
    logs.mkdir()
    with tempfile.TemporaryDirectory(prefix="installer-") as tmp:
        work = Path(tmp)
        archive = unpack(cache, work, "libarchive", lock["libarchive"]) / "libarchive"
        xz = unpack(cache, work, "xz", lock["xz"]) / "src/liblzma"
        args = argparse.Namespace(toolchain_cache=cache / "toolchains/cosmocc", compile_timeout=120)
        report = dict(commands=[], input_reports={}, host=ape.host_facts())
        original = ape.verify_inputs(args, report, logs, source=False)
        tools = ape.native_toolchain(args, report, logs, original) / "bin"
        configure(work, archive, xz)
        (work / "lib/.aarch64").mkdir(parents=True)
        compile_library(work, tools, "libarchive", [archive / f"archive_{s}.c" for s in ARCHIVE],
                        ["-DHAVE_CONFIG_H", "-DLIBARCHIVE_STATIC", "-I.", f"-I{archive}",
                         *(f"-D{fn}=qaplet_archive_{fn}" for fn in ARCHIVE_ALLOCATORS)], jobs)
        check_archive_hooks(work, tools)
        compile_library(work, tools, "liblzma",
                        [xz / d / (s + ".c") for d, names in LZMA.items() for s in names.split()],
                        ["-D_GNU_SOURCE", "-include", "xz.h", f"-I{xz}/api",
                         *(f"-I{xz}/{d}" for d in (*LZMA, "simple", "delta"))], jobs)
        libraries = {str(p.relative_to(work)): sha256(p) for p in (work / "lib").rglob("*.a")}
        if len(libraries) != 4 or libraries != lock["libraries"]:
            raise ValueError(f"Unexpected installer archives: {libraries}")
        for directory in ("include", "lib"):
            shutil.copytree(work / directory, output / directory)
        (logs / "toolchain.json").write_text(json.dumps(report, indent=2) + "\n")
    files = {str(p.relative_to(output)): sha256(p) for d in ("include", "lib")
             for p in sorted((output / d).rglob("*")) if p.is_file()}
    result = dict(recipe_sha256=recipe_id, inputs=recipe, files=files)
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=6)
    args = parser.parse_args()
    print(json.dumps(prepare(args.cache, args.output, jobs=args.jobs), indent=2))
