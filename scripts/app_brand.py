# SPDX-License-Identifier: MIT
"""Prototype edition metadata for the two bounded, local launch-mode fixtures."""
from contextlib import contextmanager
from pathlib import Path
import binascii
import ctypes
import os
import sys
import tempfile
import hashlib
import io
import struct
import zipfile
import zlib

from build_ape import headers
from qjb_offsets import verify_embedded
from qjb_preview import gui_subsystem_offset


THEMES = {"Orbit": (36, 88, 175), "Tide": (8, 118, 103)}


def require(ok, message):
    if not ok:
        raise ValueError(message)


@contextmanager
def staged(output):
    """Publish a verified file or directory in a trusted private parent.

    Use a same-filesystem atomic no-replace operation even when a new, empty
    destination directory appears during validation. Never unlink a target.
    """
    if os.path.lexists(output):
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        item = Path(temporary) / output.name
        yield item
        if sys.platform == "linux":
            # Ubuntu producer. Ordinary rename may clobber an empty directory.
            rename = ctypes.CDLL(None, use_errno=True).renameat2
            rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                               ctypes.c_char_p, ctypes.c_uint]
            if rename(-100, os.fsencode(item), -100, os.fsencode(output), 1):
                error = ctypes.get_errno()
                raise OSError(error, os.strerror(error), output)
        elif os.name == "nt":
            os.rename(item, output)  # Never replaces an existing target on Windows.
        else:
            raise RuntimeError("No verified no-replace operation on this platform")


def icon(name, size=32):
    """Original shapes generated from a ring and from two wave crests."""
    import math

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", binascii.crc32(tag + data)))

    def pixel(x, y):
        x, y = ((v + 0.5) / size * 32 - 16 for v in (x, y))
        if max(abs(x)-9, 0)**2 + max(abs(y)-9, 0)**2 > 49:
            return bytes(4)
        if name == "Orbit":
            lit = 6.5 <= math.hypot(x, y) <= 9.5 or (x-6)**2+(y+6)**2 < 12
        else:
            lit = abs(x) <= 10 and abs(abs(y-2.5*math.sin(x*0.31))-3.5) < 1.8
        return bytes((255, 251, 236, 255) if lit else (*THEMES[name], 255))

    rows = b"".join(b"\0" + b"".join(pixel(x, y) for x in range(size)) for y in range(size))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, level=9)) + chunk(b"IEND", b""))


def pad(data):
    return data + bytes(-len(data) % 4)


VERSIONS = {"Orbit": (1, 0, 0, 0), "Tide": (1, 1, 0, 0)}


def app_id(name):
    return "org.qaplet.sample." + name


def version_info(name):
    def wide(value):
        return (value + "\0").encode("utf-16le")

    def block(tag, value=b"", children=(), text=True):
        length = len(value)//2 if text else len(value)
        out = pad(struct.pack("<HHH", 0, length, int(text)) + wide(tag)) + value
        for child in children:
            out = pad(out) + child
        return struct.pack("<H", len(out)) + out[2:]

    a, b, c, d = VERSIONS[name]
    ms, ls = a << 16 | b, c << 16 | d
    version = ".".join(map(str, VERSIONS[name]))
    fixed = struct.pack("<13I", 0xFEEF04BD, 0x10000, ms, ls, ms, ls, 63, 0, 0x40004, 1, 0, 0, 0)
    entries = {"FileDescription": name, "ProductName": name, "FileVersion": version,
               "ProductVersion": version, "OriginalFilename": name + ".exe"}
    table = block("040904B0", children=[block(k, wide(v)) for k, v in entries.items()])
    language = block("Translation", struct.pack("<HH", 1033, 1200), text=False)
    return block("VS_VERSION_INFO", fixed, [block("StringFileInfo", children=[table]),
                                            block("VarFileInfo", children=[language])], text=False)


def resources(name, rva):
    png = icon(name)
    group = struct.pack("<HHHBBBBHHIH", 0, 1, 1, 32, 32, 0, 0, 1, 32, len(png), 1)
    # PE resource directory: type / integer name / language / data entry.
    identity = (app_id(name) + "\0").encode("utf-16le")
    members = [(3, png), (10, identity), (14, group), (16, version_info(name))]
    root = 16 + 8*len(members)
    tree = bytearray(root + 64*len(members))

    def directory(offset, count):
        struct.pack_into("<IIHHHH", tree, offset, 0, 0, 0, 0, 0, count)

    directory(0, len(members))
    for i, (kind, data) in enumerate(members):
        pos = root + i*64
        struct.pack_into("<II", tree, 16+i*8, kind, pos | (1 << 31))
        directory(pos, 1)
        struct.pack_into("<II", tree, pos+16, 1, (pos+24) | (1 << 31))
        directory(pos+24, 1)
        struct.pack_into("<II", tree, pos+40, 1033, pos+48)
        struct.pack_into("<IIII", tree, pos+48, rva+len(tree), len(data), 0, 0)
        tree.extend(pad(data))
    return bytes(tree)


def brand(image, template, name, output):
    """Use only the known app host and pre-existing empty, non-LOAD alignment gaps."""
    require(name in THEMES, "unknown example")
    before = verify_embedded(image)["embedded"]
    source = image.read_bytes()
    pos = gui_subsystem_offset(template)
    require(source[pos:pos+2] == b"\2\0", "requires a GUI host")
    with zipfile.ZipFile(io.BytesIO(template)) as archive:
        top = archive.start_dir
    require(source[:top] == template[:pos] + b"\2" + template[pos+1:top], "different template")
    # Mach-O starts immediately after the four PE section records. Keep it and
    # the original PE header in place. Publish an extended copy in DOS padding.
    pe = pos - 92
    ptr = 0x1018
    section = pe+152
    page = 4096
    require(struct.unpack_from("<H", template, pe+6)[0] == 4 and
            struct.unpack_from("<II", template, pe+56) == (page, page) and
            section+160 < top and ptr+464 < pe and not any(source[ptr:ptr+464]),
            "unsupported PE alignment or layout")
    raw = 0
    for i in range(4):
        length, start = struct.unpack_from("<II", source, section+40*i+16)
        raw = max(raw, start+length)
    require(raw % page == 0 and raw+page < top and not any(source[raw:raw+page]),
            "host has no unused aligned section gap")
    original = headers(image, ())
    for cpu in original["slices"]:
        for seg in cpu["load_segments"]:
            left = seg["offset"]
            right = left + seg["size_bytes"]
            for begin, end in [(60, 64), (ptr, ptr+464), (raw, raw+page)]:
                require(end <= left or right <= begin, "would overlap executable LOAD")
    rva, = struct.unpack_from("<I", source, pe+80)
    data = resources(name, rva)
    require(len(data) <= page and rva % page == 0, "resource page does not fit")
    out = bytearray(source)
    struct.pack_into("<I", out, 60, ptr)
    out[ptr:ptr+152] = source[pe:pe+152]
    struct.pack_into("<H", out, ptr+6, 5)
    struct.pack_into("<H", out, ptr+20, 240)
    init, = struct.unpack_from("<I", source, pe+32)
    struct.pack_into("<I", out, ptr+32, init+page)
    struct.pack_into("<I", out, ptr+80, rva+page)
    struct.pack_into("<I", out, ptr+132, 16)
    struct.pack_into("<II", out, ptr+152, rva, len(data))
    out[ptr+264:ptr+424] = source[section:section+160]
    struct.pack_into("<8sIIIIIIHHI", out, ptr+424, b".rsrc", len(data), rva, page, raw,
                     0, 0, 0, 0, 0x40000040)
    out[raw:raw+len(data)] = data
    with staged(output) as pending:
        with pending.open("xb") as stream:
            stream.write(out)
        require(headers(pending, ()) == original and verify_embedded(pending)["embedded"] == before,
                "executable or QJB offset changed")
        pending.chmod(0o755)
    return dict(name=name, app_id=app_id(name), version=".".join(map(str, VERSIONS[name])),
                sha256=hashlib.sha256(out).hexdigest(), pe=ptr, original_pe=pe,
                rva=rva, raw=raw, size=len(data), package=before,
                icon_sha256=hashlib.sha256(icon(name)).hexdigest())
