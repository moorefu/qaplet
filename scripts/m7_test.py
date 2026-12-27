#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run an opt-in M7 file-lifecycle test against the real application reader."""
import argparse
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import threading
import time
import zipfile

from m7_assets import ROOT, build

WINDOWS = os.name == 'nt'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def snapshot(child, path):
    if WINDOWS:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        process = ctypes.c_void_p(int(child._handle))
        class ProcessMemoryCountersEx(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong), ('PageFaultCount', ctypes.c_ulong),
                        ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                        ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t),
                        ('PrivateUsage', ctypes.c_size_t)]

        values = ProcessMemoryCountersEx()
        width = values.cb = ctypes.sizeof(values)
        handles = ctypes.c_ulong()
        if not (kernel.K32GetProcessMemoryInfo(process, ctypes.byref(values), width) and
                kernel.GetProcessHandleCount(process, ctypes.byref(handles))):
            raise ctypes.WinError(ctypes.get_last_error())
        # Read access with share mode zero must fail until the child releases
        # its external file. An executable itself remains in use until exit.
        result = dict(peak_kib=values.PeakWorkingSetSize // 1024, rss_kib=values.WorkingSetSize // 1024, handles=handles.value,
                      private_commit_kib=values.PrivateUsage // 1024)
        # Virtual commitment by kind at this barrier. Neither residency nor
        # the transient peak of a mapped view can be inferred from this.
        class Region(ctypes.Structure):
            _fields_ = [('base', ctypes.c_uint64), ('allocation', ctypes.c_uint64),
                        ('protection', ctypes.c_uint32), ('partition', ctypes.c_uint16),
                        ('size', ctypes.c_uint64), ('state', ctypes.c_uint32),
                        ('permissions', ctypes.c_uint32), ('kind', ctypes.c_uint32)]

        buckets = {0x20000: 'private', 0x40000: 'mapped', 0x1000000: 'image'}
        committed = dict.fromkeys(buckets.values(), 0)
        region = Region()
        address = 0
        while kernel.VirtualQueryEx(process, ctypes.c_void_p(address), ctypes.byref(region), ctypes.sizeof(region)):
            if region.state == 0x1000 and region.kind in buckets:
                committed[buckets[region.kind]] += region.size // 1024
            require(region.base + region.size > address, 'Invalid memory region')
            address = region.base + region.size
        require(address > 0 and ctypes.get_last_error() == 87, 'Incomplete region scan')
        result['committed_kib'] = committed
        if path.name == 'assets.qap':
            kernel.CreateFileW.restype = ctypes.c_void_p
            token = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
            if token == ctypes.c_void_p(-1).value:
                result['exclusive_error'] = ctypes.get_last_error()
            else:
                require(kernel.CloseHandle(ctypes.c_void_p(token)), 'CloseHandle')
                result['exclusive_error'] = 0
        return result
    proc = Path('/proc') / str(child.pid)
    values = {}
    for line in (proc / 'status').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('VmRSS', 'VmHWM', 'RssAnon', 'RssFile', 'VmSize'):
            values[key] = int(value.split()[0])
    mapped = sum((int(span.split('-')[1], 16) - int(span.split('-')[0], 16)) // 1024
                 for line in (proc / 'maps').read_text().splitlines()
                 if line.endswith(' ' + str(path)) for span in [line.split()[0]])
    target = 0
    for f in (proc / 'fd').iterdir():
        try:
            target += os.readlink(f) == str(path)
        except FileNotFoundError:
            continue
    return dict(peak_kib=values['VmHWM'], rss_kib=values['VmRSS'], anon_kib=values['RssAnon'],
                file_kib=values['RssFile'], vm_kib=values['VmSize'], target_fds=target, target_mapped_kib=mapped)


def command(exe, mode):
    return ([] if WINDOWS else ['bash']) + [str(exe), mode]


def launch(exe):
    start = time.perf_counter()
    process = subprocess.run(command(exe, 'launch'), cwd=exe.parent, capture_output=True, timeout=60)
    require(process.returncode == 0 and json.loads(process.stdout) == {'launched': True}, process.stderr)
    return (time.perf_counter() - start) * 1000


def trial(exe, path, positional, mode='read', timeout_seconds=240):
    args = command(exe, mode) + (['--positional'] if positional else [])
    stages = ['before'] if mode == 'abandon' else ['before', 'open', 'closed']
    snapshots = {}
    timed_out = threading.Event()
    with tempfile.TemporaryDirectory() as folder:
        args.append('--ack-dir=' + folder)
        with subprocess.Popen(args, cwd=path.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            def stop():
                if child.poll() is None:
                    timed_out.set()
                    child.kill()

            timer = threading.Timer(timeout_seconds, stop)
            timer.start()
            try:
                result = None
                for line in child.stdout:
                    item = json.loads(line)
                    if 'stage' in item:
                        stage = item['stage']
                        require([*snapshots, stage] == stages[:len(snapshots) + 1], stage)
                        snapshots[stage] = snapshot(child, path)
                        (Path(folder) / stage).touch(exist_ok=False)
                    else:
                        require(result is None, 'Duplicate result')
                        result = item
                stderr = child.stderr.read().decode(errors='replace')
                code = child.wait()
            except BaseException:
                child.kill()
                raise
            finally:
                timer.cancel()
                timer.join()
    if timed_out.is_set():
        raise subprocess.TimeoutExpired(args, timeout_seconds, stderr=stderr)
    require(list(snapshots) == stages, snapshots)
    if mode == 'abandon':
        require(code == 1 and stderr.strip() == 'qaplet: code=7 Abandoned reader' and result is None,
                (code, stderr, result))
        return dict(exit=code, reason=stderr, timed_out=False)
    require(code == 0 and not stderr and result, (code, stderr))
    if path.name == 'assets.qap':
        key = 'exclusive_error' if WINDOWS else 'target_fds'
        require([s[key] for s in snapshots.values()] == [0, 32 if WINDOWS else 1, 0], snapshots)
    result['memory'] = snapshots
    result['timed_out'] = False
    return result


def allocation(path):
    facts = path.stat()
    if WINDOWS:
        import msvcrt
        import stat
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)

        class StandardInfo(ctypes.Structure):
            _fields_ = [('allocated', ctypes.c_int64), ('length', ctypes.c_int64),
                        ('links', ctypes.c_ulong), ('pending', ctypes.c_byte), ('directory', ctypes.c_byte)]

        info = StandardInfo()
        with path.open('rb') as file:
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(file.fileno()))
            if not kernel.GetFileInformationByHandleEx(handle, 1, ctypes.byref(info), ctypes.sizeof(info)):
                return dict(kind='unknown', error=ctypes.get_last_error())
        require(facts.st_size == info.length, 'Size changed during measurement')
        allocated = info.allocated
        sparse = bool(facts.st_file_attributes & stat.FILE_ATTRIBUTE_SPARSE_FILE)
        return dict(kind='sparse' if sparse else 'allocated' if allocated >= facts.st_size else 'unknown',
                    allocated_bytes=allocated, attributes=facts.st_file_attributes)
    allocated = facts.st_blocks * 512
    with path.open('rb') as file:
        try:
            hole = os.lseek(file.fileno(), 0, os.SEEK_HOLE)
        except OSError as exc:
            return dict(kind='unknown', allocated_bytes=allocated, error=str(exc))
    return dict(kind='sparse' if hole < facts.st_size else 'allocated' if allocated >= facts.st_size else 'unknown',
                allocated_bytes=allocated, first_hole=hole)


def framing(path, info):
    with zipfile.ZipFile(path) as archive:
        member = archive.getinfo('assets/data')
        require(member.compress_type == zipfile.ZIP_STORED and member.file_size == info['size'], 'STORE')
        if not info['external']:
            return 'ZIP32'
        with path.open('rb') as file:
            file.seek(-98, 2)
            end = file.read(98)
        require(end[:4] == b'PK\x06\x06' and end[56:60] == b'PK\x06\x07' and
                end[76:80] == b'PK\x05\x06' and int.from_bytes(end[64:72], 'little') == info['fileSize'] - 98,
                'Missing ZIP64 end and locator')
        return 'ZIP64'


def measure(exe, positional, sidecar=None):
    exe = exe.resolve(strict=True)
    external = exe.with_name('assets.qap') if sidecar is None else sidecar.resolve(strict=True)
    require(external.name == 'assets.qap', 'Expected assets.qap')
    path = external if external.exists() else exe
    evidence = dict(host=platform.platform(), bytes=path.stat().st_size, exe_bytes=exe.stat().st_size)
    if hasattr(os, 'posix_fadvise'):
        with path.open('rb') as handle:
            try:
                os.posix_fadvise(handle.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
                evidence['advice'] = 'requested'
            except OSError as exc:
                evidence['advice'] = str(exc)
    evidence.update(first_ms=launch(exe), repeat_ms=launch(exe))
    row = trial(exe, path, positional)
    require(row['retainedBuffer'] == row['protectedDigest'], 'retained Buffer')
    info = row['info']
    base, size = int(info['offset']), info['size']
    require(base % 65536 == 0 and info['fileSize'] == evidence['bytes'], info)
    require(info['external'] == (path == external), 'wrong path')
    expected = 'ReadFile-at' if positional else 'FILEMAP'
    require(info['backend'] == (expected if WINDOWS else 'pread'), info)
    evidence.update(allocation=allocation(path), format=framing(path, info),
                    scope='instrumented reader fixture', positional=positional)
    require(row['scanBytes'] == size, 'Logical scan bytes')
    with path.open('rb') as f:
        def read(offset, length):
            f.seek(base + offset)
            data = f.read(length)
            require(len(data) == length, 'short reference')
            return data

        require(row['protectedDigest'] == sha256(read(65535, 2)).hexdigest(), '64 KiB boundary')
        pair = [sha256(read(pos, 4096)).hexdigest() for pos in (info['block'] - 1, size - 4096)]
        require(pair == row['pair'], 'concurrent windows')
        require(sha256(read(65, 8)).hexdigest() == row['pendingHash'], 'in-flight read')
        crossings = []
        for pos in (2**32 - base, 2**32):
            if 0 < pos < size:
                crossings.append(dict(start=pos - 1, absolute=base + pos - 1,
                                      sha256=sha256(read(pos - 1, 2)).hexdigest()))
        require(crossings == row['crossings'], '32-bit boundary')
        seed, digest = 347, sha256()
        for _ in range(64):
            seed = (1664525 * seed + 1013904223) % 2**32
            digest.update(read(seed % (size - 4095), 4096))
        require(digest.hexdigest() == row['randomDigest'], 'random samples')
        digest = sha256()
        for pos in range(0, size, 1 << 20):
            digest.update(read(pos, min(1 << 20, size - pos)))
        require(digest.hexdigest() == row['sequential'] == info['sha256'], 'sequential digest')
    if evidence['allocation']['kind'] == 'allocated':
        row['verified_mib_s'] = size * 1000 / (1 << 20) / row['sequentialMs']
    pressure = trial(exe, path, positional, 'pressure')
    require(pressure['slots'] == [128, 128, 128], pressure)
    evidence.update(scan=row, pressure=pressure, abandoned=trial(exe, path, positional, 'abandon'))
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    command_line = parser.add_subparsers(dest='operation', required=True)
    prepare = command_line.add_parser('prepare')
    prepare.add_argument('cli', type=Path)
    prepare.add_argument('directory', type=Path)
    prepare.add_argument('input', type=Path)
    prepare.add_argument('--external', action='store_true')
    run = command_line.add_parser('run')
    run.add_argument('exe', type=Path)
    run.add_argument('report', type=Path)
    run.add_argument('--positional', action='store_true')
    run.add_argument('--sidecar', type=Path, help='read an existing pinned assets.qap in place')
    args = parser.parse_args()
    if args.operation == 'prepare':
        require(args.input.stat().st_size >= 1 << 20, 'need at least 1 MiB')
        print(build(args.cli, args.directory, 'check', {'data': args.input}, args.external,
                    ROOT / 'tests/fixtures/m7/read.mjs'))
    else:
        try:
            data = measure(args.exe, args.positional, args.sidecar)
        except subprocess.TimeoutExpired as error:
            with args.report.open('x', encoding='utf-8') as report:
                print(json.dumps(dict(timed_out=True, error=str(error), stderr=str(error.stderr))), file=report)
            raise
        with args.report.open('x', encoding='utf-8') as report:
            print(json.dumps(data, indent=2), file=report)
        print(args.report, data['allocation']['kind'], data['scan'].get('verified_mib_s'), 'MiB/s')
