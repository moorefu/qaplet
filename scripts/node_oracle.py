#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Explicit, test-only acquisition and same-byte fixture differential runner."""
import argparse
import copy
from contextlib import ExitStack, contextmanager
import ctypes
import errno
import hashlib
import json
import math
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import threading
import time
import uuid
import zipfile

from evidence import read_json
from foundation import command, host_facts
from workflow_support import guard_evidence_outputs, identity, now, write_json

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "toolchains/node-oracle.lock.json"
TARGETS = {
    "linux-x64": ("Linux", "x86_64"),
    "win-x64": ("Windows", "x86_64"),
    "darwin-x64": ("Darwin", "x86_64"),
    "darwin-arm64": ("Darwin", "aarch64"),
    "linux-arm64": ("Linux", "aarch64"),
}
TRANSLATED, APPLE_SILICON = "sysctl.proc_translated", "hw.optional.arm64"
DARWIN_PS = ("/bin/ps", "-Aww", "-o", "pid=", "-o", "pgid=", "-o", "state=")
DARWIN_PS_TIMEOUT = 3


def darwin_sysctl(name):
    # Translation is specific to the calling process. A separately launched
    # sysctl executable could select a different slice of a universal binary.
    sysctl = ctypes.CDLL(None, use_errno=True).sysctlbyname
    sysctl.argtypes = (ctypes.c_char_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t),
                       ctypes.c_void_p, ctypes.c_size_t)
    sysctl.restype = ctypes.c_int
    value = ctypes.c_int()
    size = ctypes.c_size_t(ctypes.sizeof(value))
    ctypes.set_errno(0)
    if sysctl(name.encode("ascii"), ctypes.byref(value), ctypes.byref(size), None, 0) != 0:
        return {"errno": ctypes.get_errno(), "size_bytes": None, "value": None}
    return {"errno": 0, "size_bytes": size.value, "value": value.value}


def darwin_sysctl_value(record):
    if not isinstance(record, dict):
        return None
    if (type(record.get("errno")) is int and record["errno"] == 0 and type(record.get("size_bytes")) is int
            and record["size_bytes"] == 4 and type(record.get("value")) is int and record["value"] in (0, 1)):
        return record["value"]
    if record == {"errno": errno.ENOENT, "size_bytes": None, "value": None}:
        return 0
    return None


def measured_host():
    host = host_facts()
    if host["os"] == "Darwin":
        probes = {key: darwin_sysctl(key) for key in (TRANSLATED, APPLE_SILICON)}
        translated = darwin_sysctl_value(probes[TRANSLATED])
        arm = darwin_sysctl_value(probes[APPLE_SILICON])
        host.update(translation=probes, cpu={1: "aarch64", 0: "x86_64"}.get(arm, "unknown"),
                    execution_mode={1: "translated", 0: "native"}.get(translated, "unknown"))
    return host


def require_native_host(host, target):
    system, arch = TARGETS[target]
    if host["os"] != system or host["execution_arch"] != arch:
        raise ValueError(f"{target}: requested Oracle target does not match execution host")
    if system == "Darwin":
        probes = host.get("translation", {})
        if (not isinstance(probes, dict) or darwin_sysctl_value(probes.get(TRANSLATED)) != 0 or
                darwin_sysctl_value(probes.get(APPLE_SILICON)) != int(arch == "aarch64")):
            raise ValueError(f"{target}: native Apple CPU and translation readback required")
    if host["cpu"] != arch or host["execution_mode"] != "native":
        raise ValueError(f"{target}: native OS/CPU/execution identity required")
    if not isinstance(host["kernel"], str) or not host["kernel"] or type(host["page_size"]) is not int or host["page_size"] <= 0:
        raise ValueError(f"{target}: actual kernel and OS page size required")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@contextmanager
def obtain(url, path, fetch, limit):
    """Only publish a new original when the caller's validation succeeds."""
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= limit:
            raise ValueError("Invalid cached original: " + str(path))
        yield path
        return
    if not fetch:
        raise ValueError("not_run: missing original " + str(path))
    from workflow_support import download_archive

    temporary = path.with_name(path.name + ".download-" + uuid.uuid4().hex)
    try:
        download_archive(url, temporary, limit, redirects=False)
        yield temporary
        os.link(temporary, path)
        temporary.unlink()
    except (OSError, ValueError) as error:
        raise ValueError(f"Rejected {url} (staging path {temporary}): {error}") from error


def checked(path, expected):
    actual = identity(path)
    if actual["sha256"] != expected:
        raise ValueError("digest mismatch: " + str(path))
    return actual


def checksum_records(path):
    records = {}
    for line in path.read_text(encoding="ascii").splitlines():
        digest, name = line.split()
        if name in records:
            raise ValueError("Duplicate official checksum: " + name)
        records[name] = digest
    return records


def signing_fingerprints(stdout):
    return [line.split()[-1] for line in stdout.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]


def verify_signature(args, report, lock, sig, sums, label):
    signature = report["signature"]
    signature["keyring"] = identity(args.keyring)
    cmd = ["gpgv", "--status-fd=1", "--keyring", str(args.keyring.resolve()), str(sig), str(sums)]
    raw = args.report.parent / (args.report.stem + "-raw")
    raw.mkdir(exist_ok=label == "signature" and "command" in signature)
    record, stdout, _ = command(cmd, raw, label, 30)
    record["logs"] = {name: identity(record[name + "_log"]) for name in ("stdout", "stderr")}
    valid = signing_fingerprints(stdout)
    trusted = bool(valid) and all(fp in lock["signature_primary_fingerprints"] for fp in valid)
    passed = record["exit_code"] == 0 and not record["timed_out"] and trusted
    signature.update(command=record, verification="verified" if passed else "failed", signing_fingerprints=valid)
    if not passed:
        raise ValueError("Signature verification failed")


def acquire(args, report):
    from startup import ci_facts

    lock = load(LOCK)
    args.cache.mkdir(parents=True, exist_ok=True)
    ci = ci_facts()
    if ci is not None:
        report["ci"] = ci
    report.update(lock=identity(LOCK), version=lock["version"], targets={},
                  signature={"obtained": False, "verification": "not_run"})
    # Verify existing originals before any other missing input is considered.
    for target in args.target:
        entry = lock["targets"][target]
        path = args.cache / entry["archive"]
        if path.is_file():
            checked(path, entry["sha256"])
    sums = args.cache / "SHASUMS256.txt"
    sig = args.cache / "SHASUMS256.txt.sig"
    with ExitStack() as stage:
        table = stage.enter_context(obtain(lock["checksums_source"], sums, args.fetch, 1024 * 1024))
        records = checksum_records(table)
        for target in args.target:
            entry = lock["targets"][target]
            if records.get(entry["archive"]) != entry["sha256"]:
                raise ValueError("Official checksum differs from pinned digest")
        try:
            signed = stage.enter_context(obtain(lock["source"] + sig.name, sig, args.fetch, 65536))
        except (OSError, ValueError) as error:
            if args.keyring or sig.exists() or sig.is_symlink():
                raise
            report["signature"]["error"] = str(error)
        else:
            if args.keyring and (signed != sig or table != sums):
                verify_signature(args, report, lock, signed, table, "staged-signature")
    report["checksums"] = dict(identity(sums), source=lock["checksums_source"])
    if sig.is_file():
        report["signature"].update(obtained=True, original=identity(sig), source=lock["source"] + sig.name)
    if args.keyring:
        # The independent reader binds gpgv argv to the final original paths.
        verify_signature(args, report, lock, sig, sums, "signature")
    for target in args.target:
        entry = lock["targets"][target]
        path = args.cache / entry["archive"]
        url = lock["source"] + entry["archive"]
        with obtain(url, path, args.fetch, 128 * 1024 * 1024) as candidate:
            verified = checked(candidate, entry["sha256"])
        report["targets"][target] = dict(verified, path=str(path.resolve()), source=url, status="verified")
    report["status"] = "pass"


def oracle_binary(cache, target, lock):
    """Extract only the selected executable; compare its bytes on every use."""
    entry = lock["targets"][target]
    archive = cache / entry["archive"]
    original = checked(archive, entry["sha256"])
    prefix = entry["archive"].removesuffix(".tar.xz").removesuffix(".zip")
    member = prefix + "/" + entry["binary"]
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as package:
            data = package.read(member)
    else:
        with tarfile.open(archive, "r:xz") as package:
            data = package.extractfile(member).read()
    destination = cache / "executables" / target / Path(entry["binary"]).name
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    if destination.exists():
        checked(destination, digest)
    else:
        destination.write_bytes(data)
        destination.chmod(0o755)
    return destination.resolve(), original, identity(destination)


def json_field(value, pointer):
    if not pointer.startswith("/"):
        raise ValueError("Field selectors must be explicit JSON pointers")
    parent = value
    parts = pointer[1:].split("/")
    for part in parts[:-1]:
        parent = parent[int(part)] if isinstance(parent, list) else parent[part]
    key = int(parts[-1]) if isinstance(parent, list) else parts[-1]
    return parent, key


def normalize(value, rules, observation):
    result = copy.deepcopy(value)
    for rule in rules:
        parent, key = json_field(result, rule["field"])
        original = parent[key]
        if rule["kind"] == "cwd-root":
            root = observation["command"]["cwd"]
            separator = "\\" if PureWindowsPath(root).drive else "/"
            if not isinstance(original, str) or not (original == root or original.startswith(root + separator)):
                raise ValueError("Path does not belong to declared side root: " + rule["field"])
            parent[key] = "<CWD>" + original[len(root):]
        elif rule["kind"] == "pid":
            if original != observation["pid"]:
                raise ValueError("PID normalization did not match actual child")
            parent[key] = "<PID>"
        else:
            raise ValueError("Unknown field normalization")
    return result


def posix_group_live(group, proc_root=Path('/proc')):
    """Observe live members without signalling guessed PIDs; Linux only."""
    count = 0
    try:
        if not (proc_root / 'self/stat').is_file():
            return None
        # scandir reports enumeration failures; glob may silently skip them.
        with os.scandir(proc_root) as entries:
            for entry in entries:
                if not entry.name.isdigit():
                    continue
                try:
                    fields = (Path(entry.path) / 'stat').read_text(encoding='utf-8').rpartition(')')[2].split()
                    if int(fields[2]) == group and fields[0] not in ('Z','X'):
                        count += 1
                except FileNotFoundError:
                    pass  # An exiting process can disappear during observation.
    except (OSError,ValueError,IndexError):
        return None
    return count


def darwin_group_state(stdout, group, runner_pid):
    """Return (leader exited, live group members) from a complete Darwin ps table."""
    processes = {}
    try:
        for line in stdout.decode("ascii").splitlines():
            pid_text, group_text, state = line.split()
            pid, pgid = int(pid_text), int(group_text)
            if pid <= 0 or pgid < 0 or pid in processes:
                return None, None
            processes[pid] = (pgid, state[0])
        runner_group, runner_state = processes[runner_pid]
        leader_group, leader_state = processes[group]
    except (KeyError, ValueError):
        return None, None
    if runner_group == group or runner_state == "Z" or leader_group != group:
        return None, None
    return leader_state == "Z", sum(pgid == group and state != "Z" for pgid, state in processes.values())


def darwin_group_sample(group, *, deadline=None):
    # On busy Macs ps can write the full table and still need over a second
    # to exit. Keep the old one-second ceiling near the enclosing deadline.
    remaining = deadline - time.monotonic() if deadline is not None else 0
    timeout = min(DARWIN_PS_TIMEOUT, max(1, remaining))
    try:
        sample = subprocess.run(DARWIN_PS, env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=timeout)
        stdout, stderr, exit_code = sample.stdout, sample.stderr, sample.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, exit_code = error.stdout or b"", error.stderr or b"", None
    except OSError as error:
        stdout, stderr, exit_code = b"", str(error).encode("utf-8"), None
    state = darwin_group_state(stdout, group, os.getpid()) if exit_code == 0 and not stderr else (None, None)
    return exit_code, stdout, stderr, state


def save_darwin_group_sample(capture, phase, sample):
    exit_code, stdout, stderr, _ = sample
    logs = {}
    for stream, data in (("stdout", stdout), ("stderr", stderr)):
        path = capture / f"group-{phase}.{stream}.log"
        path.write_bytes(data)
        logs[stream] = identity(path)
    return {"argv": list(DARWIN_PS), "exit_code": exit_code, "logs": logs}


def retire_darwin_group(group, capture, before):
    exited, retained = before[3]
    sent = False
    signal_error = None
    if not exited or retained != 0:
        try:
            os.killpg(group, signal.SIGKILL)
            sent = True
        except OSError as error:
            signal_error = error.errno
    deadline = time.monotonic() + 3
    after = darwin_group_sample(group, deadline=deadline)
    while after[3][1] not in (0, None) and time.monotonic() < deadline:
        time.sleep(.02)
        after = darwin_group_sample(group, deadline=deadline)
    live = after[3][1]
    complete = None if retained is None or live is None else live == 0
    if signal_error not in (None, errno.ESRCH, errno.EPERM):
        complete = None
    return {"scope": "owned POSIX process group", "group_sigkill_sent": sent,
            "group_signal_errno": signal_error, "escaped_sessions_claimed": False,
            "descendants_reaped_by_runner": False, "retained_processes_before_cleanup": retained,
            "live_group_members_after": live, "complete": complete,
            "darwin_group": {"runner_pid": os.getpid(),
                             "before": save_darwin_group_sample(capture, "before", before),
                             "after": save_darwin_group_sample(capture, "after", after)}}


def retain_prefixes(pending, paths, budget):
    observed = {name:path.stat().st_size if path.exists() else 0 for name,path in pending.items()}
    remaining = budget
    for name,path in pending.items():
        if not path.exists():
            continue
        with path.open('rb') as source, paths[name].open('wb') as target:
            while remaining:
                block = source.read(min(65536,remaining))
                if not block:
                    break
                target.write(block)
                remaining -= len(block)
        # Windows Job accounting can precede final kernel handle disposal.
        # Observe release of this exact owned capture under a finite deadline.
        release_deadline = time.monotonic()+3
        while True:
            try:
                path.unlink()
                break
            except PermissionError:
                if os.name != 'nt' or time.monotonic() >= release_deadline:
                    raise
                time.sleep(.01)
    return observed


SDK_PIPE_INPUT = ('sdk-fed-pipe', 'sdk-held-pipe')


def sdk_pipe_description(profile, system):
    backend = 'overlapped byte pipe' if system == 'Windows' else 'nonblocking pipe'
    return ('prefilled ' + backend if profile == 'sdk-fed-pipe' else 'empty ' + backend + ' with writer held')


def windows_sdk_input_pipe():
    import _winapi
    from asyncio.windows_utils import pipe
    import msvcrt

    # The SDK requires a FILE_FLAG_OVERLAPPED read handle. PIPE_NOWAIT on a
    # synchronous anonymous pipe still leaves it unsupported by qaplet_create_m3.
    reader, writer = pipe(overlapped=(True, False))
    read_fd = None
    try:
        read_fd = msvcrt.open_osfhandle(reader, os.O_RDONLY | os.O_BINARY)
        return read_fd, msvcrt.open_osfhandle(writer, os.O_WRONLY | os.O_BINARY)
    except BaseException:
        if read_fd is None:
            _winapi.CloseHandle(reader)
        else:
            os.close(read_fd)
        _winapi.CloseHandle(writer)
        raise


def supervised(argv, directory, timeout, environment, max_output_bytes, stdio="pipes", proc_root=Path('/proc'), *, cwd=None, stdin_bytes=b''):
    started = now()
    cwd = directory if cwd is None else cwd
    record = {"argv": argv, "cwd": str(cwd), "started_at": started, "exit_code": None,
              "timeout_seconds": timeout, "timed_out": False, "supervisor_reason": None,
              "max_output_bytes": max_output_bytes, "product_cleanup_claimed": False,
              "leader_observation": None}
    capture = directory.parent / (directory.name + "-capture")
    capture.mkdir()
    input_path = capture / "stdin.bin"
    input_path.write_bytes(stdin_bytes)
    if stdio not in ("pipes", "regular-files", "slow-pipes", "broken-output-pipe", "fed-pipe", *SDK_PIPE_INPUT):
        raise ValueError("Unknown explicit stdio profile")
    regular = stdio == "regular-files"
    slow = stdio == "slow-pipes"
    broken = stdio == "broken-output-pipe"
    sdk_pipe = stdio in SDK_PIPE_INPUT
    held = stdio == 'sdk-held-pipe'
    fed = stdio in ('fed-pipe', 'sdk-fed-pipe')
    if held and stdin_bytes:
        raise ValueError('Held stdin pipe must be empty')
    if fed and len(stdin_bytes)>512:
        raise ValueError("Prefilled stdin must fit the minimum pipe capacity")
    capture_files = regular or broken
    input_kind = ("prefilled pipe" if fed else "regular file" if stdin_bytes else "empty regular file")
    record["stdio"] = {"stdin": sdk_pipe_description(stdio, platform.system()) if sdk_pipe else input_kind,
        "stdout": "pipe with reader closed before start" if broken else "slow pipe" if slow else "regular file" if regular else "pipe",
        "stderr": "regular file" if capture_files else "pipe"}
    record["stdin"] = identity(input_path)
    paths = {stream: capture / (stream + ".log") for stream in ("stdout", "stderr")}
    for stream, path in paths.items():
        path.touch()
        record[stream + "_log"] = str(path)
    limit = threading.Event()
    mutex = threading.Lock()
    size = 0
    def collect(source, destination, delay):
        nonlocal size
        with source, destination.open("wb") as output:
            for block in iter(lambda: source.read(4096), b""):
                with mutex:
                    remaining = max(0, max_output_bytes - size)
                    output.write(block[:remaining])
                    size += min(len(block), remaining)
                    if len(block) > remaining:
                        limit.set()
                if delay:
                    time.sleep(delay)
    # Writable captures are temporary, never the immutable reported logs.
    # Their size is a polling kill threshold, not an OS disk quota. Only retained
    # prefixes share the strict combined budget; copying never reads an entire
    # oversized file into memory or hashes its discarded tail.
    pending = {name: path.with_suffix('.pending') for name,path in paths.items()}
    proc = None
    readers = []
    darwin = platform.system() == "Darwin"
    darwin_sample = None
    try:
        with ExitStack() as opened:
            if fed or held:
                windows_overlapped = sdk_pipe and os.name == 'nt'
                reader, writer = windows_sdk_input_pipe() if windows_overlapped else os.pipe()
                input_stream = opened.enter_context(os.fdopen(reader, 'rb'))
                feed = opened.enter_context(os.fdopen(writer, 'wb'))
                if sdk_pipe:
                    record['parent_input_pipe'] = {'writer_open_at_leader_exit': None}
                    if windows_overlapped:
                        record['parent_input_pipe']['overlapped_read_handle'] = True
                    else:
                        os.set_blocking(reader, False)
                        record['parent_input_pipe']['nonblocking_read_fd'] = not os.get_blocking(reader)
                if fed:
                    feed.write(stdin_bytes)
                    feed.close()
            else:
                input_stream = opened.enter_context(input_path.open('rb'))
            outputs = {name:opened.enter_context(path.open('wb')) for name,path in pending.items()} if regular else {}
            if broken:
                reader, writer = os.pipe()
                os.close(reader)
                outputs = {'stdout': opened.enter_context(os.fdopen(writer, 'wb')),
                           'stderr': opened.enter_context(pending['stderr'].open('wb'))}
                pending['stdout'].touch()
            if regular:
                record['parent_fstat_regular'] = [stat.S_ISREG(os.fstat(stream.fileno()).st_mode)
                    for stream in (input_stream, outputs['stdout'], outputs['stderr'])]
                if not all(record['parent_fstat_regular']):
                    raise OSError('Regular-file profile requires three actual regular files')
            if os.name == 'nt':
                from oracle_windows_process import OwnedProcess
                proc = OwnedProcess(argv, cwd, environment, input_stream, outputs)
                done = proc.done
            else:
                if not darwin and (not hasattr(os, 'WNOWAIT') or not hasattr(os, 'waitid')):
                    raise OSError('Safe unreaped process-group supervision unavailable')
                proc = subprocess.Popen(argv,cwd=cwd,env=environment,stdin=input_stream,
                    stdout=outputs.get('stdout',subprocess.PIPE),stderr=outputs.get('stderr',subprocess.PIPE),start_new_session=True)
                # Keep the leader waitable until its group is retired. Reaping
                # first permits its numeric group ID to be reused by outsiders.
                done = lambda: os.waitid(os.P_PID,proc.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT) is not None
            record["pid"] = proc.pid
            readers = [threading.Thread(target=collect, args=(getattr(proc, name), path, .004 if slow and name == 'stdout' else 0), daemon=True)
                       for name, path in pending.items()] if not capture_files else []
            for reader in readers:
                reader.start()
            watchdog_start = time.monotonic()
            deadline = watchdog_start + timeout
            running_at = 0.0
            while not limit.is_set():
                sample_started = time.monotonic()
                if darwin:
                    darwin_sample = darwin_group_sample(proc.pid, deadline=deadline)
                    exited, live = darwin_sample[3]
                    if live is None:
                        record['supervisor_reason'] = 'descendant_observation_unavailable'
                        break
                else:
                    exited = done()
                if exited:
                    observed_at = time.monotonic()
                    if darwin and observed_at >= deadline:
                        record.update(timed_out=True, supervisor_reason="timeout")
                        break
                    if record['leader_observation'] is None:
                        if sdk_pipe:
                            record['parent_input_pipe']['writer_open_at_leader_exit'] = not feed.closed
                        # Bound the exit between the last live observation and the
                        # first exit observation on the same clock as the watchdog.
                        record['leader_observation'] = {
                            'running_at_seconds': running_at,
                            'exited_by_seconds': observed_at - watchdog_start,
                        }
                    if not darwin:
                        live = proc.live_descendants() if os.name == 'nt' else posix_group_live(proc.pid, proc_root)
                    if live is None:
                        record['supervisor_reason'] = 'descendant_observation_unavailable'
                        break
                    if live == 0:
                        break
                else:
                    running_at = sample_started - watchdog_start
                if capture_files and sum(path.stat().st_size for path in pending.values()) > max_output_bytes:
                    limit.set()
                    break
                if time.monotonic() >= deadline:
                    record.update(timed_out=True, supervisor_reason="timeout")
                    break
                limit.wait(.02 if darwin else .01)
            if limit.is_set():
                record["supervisor_reason"] = "output_limit"
            if capture_files and sum(path.stat().st_size for path in pending.values()) > max_output_bytes:
                record["supervisor_reason"] = "output_limit"
            # Always retire the fence, including after a successful leader exit:
            # inherited writers must stop before observations can be finalized.
            if os.name == 'nt':
                record['supervisor_cleanup'] = proc.retire()
                if not record['supervisor_cleanup']['complete']:
                    record['supervisor_reason'] = 'incomplete_supervisor_cleanup'
                elif record['supervisor_cleanup']['retained_processes_before_cleanup'] and not record['supervisor_reason']:
                    record['supervisor_reason'] = 'retained_output_process'
            elif darwin:
                cleanup = retire_darwin_group(proc.pid, capture, darwin_sample or darwin_group_sample(proc.pid))
                record['supervisor_cleanup'] = cleanup
                if cleanup['complete'] is None:
                    record['supervisor_reason'] = record['supervisor_reason'] or 'descendant_observation_unavailable'
                elif not cleanup['complete']:
                    record['supervisor_reason'] = 'incomplete_supervisor_cleanup'
                elif cleanup['retained_processes_before_cleanup'] and not record['supervisor_reason']:
                    record['supervisor_reason'] = 'retained_output_process'
            else:
                retained = posix_group_live(proc.pid, proc_root)
                os.killpg(proc.pid, signal.SIGKILL)
                record['supervisor_cleanup'] = {'scope':'owned POSIX process group',
                    'group_sigkill_sent':True, 'escaped_sessions_claimed':False,
                    'retained_processes_before_cleanup':retained,'descendants_reaped_by_runner':False}
                deadline = time.monotonic()+3
                while posix_group_live(proc.pid, proc_root) not in (0,None) and time.monotonic()<deadline:
                    time.sleep(.01)
                live = posix_group_live(proc.pid, proc_root)
                record['supervisor_cleanup']['live_group_members_after'] = live
                record['supervisor_cleanup']['complete'] = None if live is None else live == 0
                if retained is None or live is None:
                    if not record['supervisor_reason']:
                        record['supervisor_reason'] = 'descendant_observation_unavailable'
                elif live > 0:
                    record['supervisor_reason'] = 'incomplete_supervisor_cleanup'
                elif retained > 0 and not record['supervisor_reason']:
                    record['supervisor_reason'] = 'retained_output_process'
            record["exit_code"] = proc.wait(timeout=5)
            for reader in readers:
                reader.join(timeout=1)
            if any(reader.is_alive() for reader in readers):
                record["supervisor_reason"] = "retained_output_pipe"
                for reader in readers:
                    reader.join(timeout=1)
            if limit.is_set():
                record["supervisor_reason"] = "output_limit"
    except (OSError, subprocess.SubprocessError) as error:
        record["supervisor_reason"] = "spawn_or_supervisor_failure"
        record["error"] = str(error)
    finally:
        if proc is not None:
            if os.name == 'nt':
                try:
                    if 'supervisor_cleanup' not in record:
                        record['supervisor_cleanup'] = proc.retire()
                finally:
                    proc.close()
            elif 'supervisor_cleanup' not in record:
                try:
                    if darwin:
                        record['supervisor_cleanup'] = retire_darwin_group(
                            proc.pid, capture, darwin_sample or darwin_group_sample(proc.pid))
                    else:
                        os.killpg(proc.pid, signal.SIGKILL)
                except (OSError, subprocess.SubprocessError) as error:
                    record['cleanup_error'] = str(error)
                try:
                    proc.wait(timeout=5)
                except subprocess.SubprocessError as error:
                    record['cleanup_error'] = str(error)
    try:
        observed = retain_prefixes(pending, paths, max_output_bytes)
        total = sum(observed.values())
        if total > max_output_bytes:
            record['supervisor_reason'] = 'output_limit'
        record['capture'] = {'retained_budget_bytes':max_output_bytes,
            'observed_temporary_bytes':observed,'observed_overshoot_bytes':max(0,total-max_output_bytes),
            'truncated':total>max_output_bytes or limit.is_set(),
            'temporary_write_limit':'polling kill threshold; no OS disk quota' if capture_files else 'bounded pipe reader',
            'copy_block_bytes':65536}
    except OSError as error:
        record.update(supervisor_reason='capture_finalize_failure',error=str(error))
    record["finished_at"] = now()
    record["logs"] = {name: identity(path) for name, path in paths.items()}
    return record


def observe(argv, fixture, case, directory, timeout, environment, max_output_bytes, proc_root=Path('/proc')):
    directory.mkdir()
    local = directory / fixture.name
    if fixture.name in ("stdout.log", "stderr.log", "stdin.bin"):
        raise ValueError("Fixture basename collides with a raw stream log")
    inputs = {}
    destinations = {fixture.name, "stdout.log", "stderr.log", "stdin.bin"}
    # Companions are explicit original bytes relative to the entry's source
    # directory. Outputs in `files` remain observations, never input copying.
    for relative in case.get("inputs", []):
        if not isinstance(relative, str):
            raise ValueError("Companion input must be a relative filename")
        parts = Path(relative)
        if (not relative or parts.is_absolute() or
                ".." in parts.parts or "\\" in relative or ":" in relative or parts.as_posix() != relative or
                relative in destinations):
            raise ValueError("Companion input must be a unique contained relative file")
        original = (fixture.parent / relative).resolve()
        target = (directory / relative).resolve()
        if not original.is_relative_to(fixture.parent) or not target.is_relative_to(directory):
            raise ValueError("Companion input escapes its fixture or case root")
        if not original.is_file():
            raise ValueError("Missing companion input: " + relative)
        destinations.add(relative)
        inputs[relative] = {"source": identity(original)}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(original.read_bytes())
        inputs[relative]["before"] = identity(target)
    local.write_bytes(fixture.read_bytes())
    before = identity(local)
    # The raw fixture is copied without a wrapper or source transformation.
    argv = [part.replace("{fixture}", str(local)).replace("{cwd}", str(directory)) for part in argv]
    arguments=case.get("arguments",[])
    if not isinstance(arguments,list) or any(not isinstance(value,str) for value in arguments):
        raise ValueError("Fixture arguments must be an array of literal strings")
    argv.extend(arguments)
    raw_input = case.get('stdin_bytes', [])
    if not isinstance(raw_input, list) or len(raw_input)>512 or any(type(byte) is not int or not 0<=byte<=255 for byte in raw_input):
        raise ValueError('Fixture stdin_bytes must be at most 512 literal bytes')
    record = supervised(argv, directory, timeout, environment, max_output_bytes, case.get("stdio", "pipes"), proc_root,
                        stdin_bytes=bytes(raw_input))
    result = {"status": "executed", "pid": record.get("pid"), "command": record, "fixture": before,
              "fixture_after": identity(local) if local.is_file() else {"exists": False}, "files": {}, "inputs": inputs}
    for relative, item in inputs.items():
        path = directory / relative
        item["after"] = identity(path) if path.is_file() else {"exists": False}
    if record["supervisor_reason"] or record["exit_code"] is None:
        result["status"] = "run_failed"
    for relative in case.get("files", []):
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory) or path == local:
            raise ValueError("Side-effect path must stay within case root and differ from fixture")
        result["files"][relative] = identity(path) if path.is_file() else {"exists": False}
    return result


CONSOLE_PIPE_TRACE = "console-pipe-trace"


def console_pipe_traces(case, target):
    contract = case["contract"]
    if contract["stderr"] != CONSOLE_PIPE_TRACE:
        return None
    if (case.get("id"), case.get("stdio"), contract["stdout"]) != (
            "31-console-pipe-pressure", "slow-pipes", "raw") or target not in TARGETS:
        raise ValueError("Console pipe trace requires the fixed case and a measured native target")
    queued = ["backpressure", "return", "drain", "callback"]
    return {"oracle": ["ready", "return", "callback"] if target == "win-x64" else queued,
            "product": queued}


def console_pipe_order_difference(case, target):
    traces = console_pipe_traces(case, target)
    return traces if traces and traces["oracle"] != traces["product"] else None


def compare(case, left, right, *, target=None):
    contract = case["contract"]
    pipe_traces = console_pipe_traces(case, target)
    pipe_payload = b"a" * 131072 + b"\n" if pipe_traces else None
    differences = []
    for relative in case.get("inputs", []):
        inputs = [side["inputs"][relative] for side in (left, right)]
        hashes = {item[stage]["sha256"] for item in inputs for stage in ("source", "before")}
        if len(hashes) != 1:
            differences.append("input:" + relative)
    for side, observed in (("oracle", left), ("product", right)):
        exit_code = observed["command"]["exit_code"]
        if exit_code != contract["exit_code"] or (pipe_traces and type(exit_code) is not int):
            differences.append(side + ":exit_code")
    values = []
    for side, observed in (("oracle", left), ("product", right)):
        value = {}
        for stream in ("stdout", "stderr"):
            raw = Path(observed["command"][stream + "_log"]).read_bytes()
            mode = contract[stream]
            if mode == "raw":
                value[stream] = raw
                if stream == "stdout" and pipe_payload is not None and raw != pipe_payload:
                    differences.append(side + ":stdout:console-pipe-payload")
            elif mode == CONSOLE_PIPE_TRACE and stream == "stderr":
                expected = (json.dumps(pipe_traces[side], separators=(",", ":")) + "\n").encode("ascii")
                if raw != expected:
                    differences.append(side + ":stderr:console-pipe-trace")
                value[stream] = None
            elif mode == "empty":
                value[stream] = raw
                if raw:
                    differences.append(stream + ":expected_empty")
            elif mode == "json":
                value[stream] = normalize(json.loads(raw), case.get("normalizations", []), observed)
            elif mode == "present":
                value[stream] = bool(raw)
                if not raw:
                    differences.append(stream + ":expected_present")
            else:
                raise ValueError("Unknown stream comparison mode: " + str(mode))
        values.append(value)
    for rule in case.get("stream_json",[]):
        stream,marker=rule["stream"],rule["marker"]
        if stream not in ("stdout","stderr") or not isinstance(marker,str) or not marker:
            raise ValueError("Stream JSON requires a literal marker")
        records=[]
        for side,observed in (("oracle",left),("product",right)):
            found=[]
            for line in Path(observed["command"][stream+"_log"]).read_text(encoding='utf-8').splitlines():
                if marker in line:
                    try:found.append(json.loads(line.split(marker,1)[1]))
                    except ValueError:pass
            if len(found)!=1:differences.append(side+":"+stream+":json-marker")
            records.append(found)
        if records[0]!=records[1]:differences.append(stream+":marked-json-fields")
    for rule in case.get("stream_orders",[]):
        stream=rule["stream"];patterns=rule["patterns"]
        if stream not in ("stdout","stderr") or not isinstance(patterns,list) or any(not isinstance(value,str) or not value for value in patterns):
            raise ValueError("Stream order requires literal nonempty patterns")
        for side,observed in (("oracle",left),("product",right)):
            raw=Path(observed["command"][stream+"_log"]).read_bytes();last=-1
            for pattern in patterns:
                position=raw.find(pattern.encode('utf-8'),last+1)
                if position<0:differences.append(side+":"+stream+":order");break
                last=position
    for stream in ("stdout", "stderr"):
        if contract[stream] != "json":
            if values[0][stream] != values[1][stream]:
                differences.append(stream)
            continue
        for rule in case.get("ranges", []):
            for value in values:
                parent, key = json_field(value[stream], rule["field"])
                number = parent[key]
                if not isinstance(number, (float, int)) or isinstance(number, bool) or not rule["min"] <= number <= rule["max"]:
                    differences.append(stream + rule["field"] + ":range")
                parent[key] = "<IN-RANGE>"
        for rule in case.get("allowed", []):
            for value in values:
                parent, key = json_field(value[stream], rule["field"])
                if parent[key] not in rule["values"]:
                    differences.append(stream + rule["field"] + ":allowed")
                parent[key] = "<ALLOWED>"
        for rule in case.get("event_orders", []):
            for value in values:
                parent, key = json_field(value[stream], rule["field"])
                events = parent[key]
                if not isinstance(events, list) or len(events) != len(set(events)):
                    differences.append(stream + rule["field"] + ":events")
                    continue
                if set(events) != set(rule["events"]):
                    differences.append(stream + rule["field"] + ":event-set")
                for before, after in rule["before"]:
                    if before not in events or after not in events or events.index(before) >= events.index(after):
                        differences.append(stream + rule["field"] + ":order")
                parent[key] = "<VALID-PARTIAL-ORDER>"
        if values[0][stream] != values[1][stream]:
            differences.append(stream + ":fields")
    for path in case.get("files", []):
        a, b = left["files"][path], right["files"][path]
        if a.get("sha256") != b.get("sha256") or a.get("size_bytes") != b.get("size_bytes") or a.get("exists") != b.get("exists"):
            differences.append("file:" + path)
    return sorted(set(differences))


def comparison(case, left, right, target):
    differences = compare(case, left, right, target=target)
    expected = case.get("expected_difference")
    if expected is not None:
        reason = expected_difference_reason(case, expected)
        if expected["target"] == target:
            file = expected["file"]
            if differences == ["file:" + file] and all(
                    observation_satisfies_difference(observed, expected, side)
                    for side, observed in (("oracle", left), ("product", right))):
                return {"status": "expected_difference", "differences": differences,
                        "known_difference": reason, "expected_difference": expected}
            differences = sorted({*differences, "expected_difference:" + file})
    result = {"status": "mismatch" if differences else "match", "differences": differences,
              "known_difference": case.get("known_difference") if differences else None}
    if not differences and (orders := console_pipe_order_difference(case, target)):
        result["console_pipe_orders"] = orders
    return result


def expected_difference_reason(case, expected):
    if (set(expected) != {"capability", "target", "file", "fixture", "oracle", "product"}
            or case.get("files") != [expected["file"]]
            or case["contract"] != {"exit_code": 0, "stdout": "empty", "stderr": "empty"}
            or any(case.get(key) for key in ("normalizations", "ranges", "allowed",
                                            "event_orders", "stream_orders", "stream_json"))):
        raise ValueError("Expected difference requires one raw file and otherwise equal empty output")
    for label in ("fixture", "oracle", "product"):
        record = expected[label]
        if (set(record) != {"size_bytes", "sha256"} or type(record["size_bytes"]) is not int
                or record["size_bytes"] < 1 or not re.fullmatch(r"[0-9a-f]{64}", record["sha256"])):
            raise ValueError("Expected difference identities require a SHA-256 and a positive size")
    if expected["oracle"] == expected["product"]:
        raise ValueError("Expected difference requires distinct original results")
    capabilities = read_json(ROOT / "compat/matrix.json")["entries"]
    for entry in capabilities:
        if entry["id"] == expected["capability"]:
            if (entry["dimension"] == "profile" and entry["modes"] == ["node"]
                    and entry["profiles"] == ["qaplet-node-initial"] and entry["platforms"] == [expected["target"]]
                    and entry["status"] == "partial" and entry["execution"] == "fail"
                    and entry["cases"] == [case["id"]] and entry["difference"]):
                return entry["difference"]
            break
    raise ValueError("Expected difference does not match a registered partial capability")


def observation_satisfies_difference(observed, expected, side):
    def matches(record, identity):
        return all(type(record.get(field)) is type(value) and record[field] == value
                   for field, value in identity.items())

    command = observed["command"]
    return (observed["status"] == "executed" and type(command["exit_code"]) is int
            and command["exit_code"] == 0 and command["timed_out"] is False
            and command["supervisor_reason"] is None
            and matches(observed["fixture"], expected["fixture"])
            and matches(observed["fixture_after"], expected["fixture"])
            and set(observed["files"]) == {expected["file"]}
            and matches(observed["files"][expected["file"]], expected[side]))


def configured_oracle(cache, target, lock, directory, environment, evidence, *, executable_override=None, host=None):
    """Verify the local archive and actual runtime profile before any fixture executes."""
    os_name, arch = target.split('-')
    require_native_host(host if host is not None else measured_host(), target)
    oracle, archive, executable = oracle_binary(cache, target, lock)
    if executable_override is not None:
        oracle = executable_override.resolve()
        executable = checked(oracle, executable['sha256'])
    evidence.update(archive=archive, executable=executable)
    package = directory / 'node_modules/qaplet-oracle-profile'
    package.mkdir(parents=True)
    (package / 'package.json').write_text(json.dumps({'name': 'qaplet-oracle-profile', 'exports': {
        'node-addons': './addons.cjs', 'module-sync': './sync.mjs', 'default': './fallback.cjs'}}), encoding='utf-8')
    (package / 'addons.cjs').write_text("module.exports = 'node-addons';\n", encoding='utf-8')
    (package / 'sync.mjs').write_text("export default 'module-sync';\n", encoding='utf-8')
    (package / 'fallback.cjs').write_text("module.exports = 'fallback';\n", encoding='utf-8')
    evidence['profile_inputs'] = [identity(path) for path in sorted(package.iterdir())]
    expression = ('JSON.stringify({version:process.version,moduleSync:process.features.require_module,'
                  "condition:require('qaplet-oracle-profile').default,platform:process.platform,arch:process.arch})")
    probe = supervised([str(oracle), *lock['flags'], '-p', expression], directory, 30,
                       environment, 8 * 1024 * 1024, 'regular-files')
    evidence['probe'] = probe
    if probe['exit_code'] != 0 or probe['supervisor_reason'] or probe['logs']['stderr']['size_bytes']:
        raise ValueError('Oracle runtime identity/profile probe failed')
    actual = load(probe['stdout_log'])
    expected = {'version': lock['version'], 'moduleSync': True, 'condition': 'module-sync',
                'platform': 'win32' if os_name == 'win' else os_name, 'arch': arch}
    if actual != expected:
        raise ValueError('Oracle runtime identity/profile probe failed')
    evidence['runtime'] = actual
    return oracle


def differential(args, report):
    if args.controlled_proc_root and (not args.controlled_probe or platform.system() != "Linux"):
        raise ValueError('--controlled-proc-root requires a Linux controlled runner probe')
    proc_root = args.controlled_proc_root or Path('/proc')
    if args.controlled_proc_root:
        report['controlled_process_observation'] = {'proc_root':str(proc_root.resolve()),
            'scope':'controlled observation source; not host /proc or product platform coverage'}
    lock = load(LOCK)
    suite = load(args.suite)
    cases = suite["cases"]
    if not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("A nonempty suite with unique case IDs is required")
    if any(not case["id"].replace("-", "").replace("_", "").isalnum() for case in cases):
        raise ValueError("Case IDs must be simple names")
    report.update(lock=identity(LOCK), suite=identity(args.suite), cases=[], host=measured_host(),
                  profile=lock["profile"], flags=lock["flags"], target=args.target,
                  scope="controlled-runner-probe" if args.controlled_probe else "public-cli-differential",
                  product_pagesize_claim="none; Oracle host facts do not establish product 64K coverage")
    report['supervisor_inputs'] = [identity(Path(__file__))]
    if os.name == 'nt':
        report['supervisor_inputs'].extend(identity(ROOT/'scripts'/name)
            for name in ('oracle_windows_process.py','svc_job_windows.py'))
    environment = dict(os.environ)
    removed = [key for key in ("NODE_OPTIONS", "NODE_PATH", "NODE_EXTRA_CA_CERTS", "NODE_ICU_DATA") if key in environment]
    for key in removed:
        del environment[key]
    report["removed_oracle_environment_keys"] = removed
    report["product_inputs"] = identity(args.product_inputs) if args.product_inputs else None
    report["acquisition"] = {"signature_verification": "not_run"}
    if args.acquisition_report:
        receipt = load(args.acquisition_report)
        if (receipt["schema"] != "qaplet.node-oracle.v1" or receipt["action"] != "acquire" or
                receipt["status"] != "pass" or receipt["lock"]["sha256"] != identity(LOCK)["sha256"]):
            raise ValueError("Acquisition receipt is not a verified receipt for this lock")
        archive = receipt["targets"].get(args.target, {})
        if archive.get("status") != "verified" or archive.get("sha256") != lock["targets"][args.target]["sha256"]:
            raise ValueError("Acquisition receipt does not verify the selected Oracle target")
        report["acquisition"] = {"report": identity(args.acquisition_report), "signature": receipt["signature"]}
    raw = args.report.parent / (args.report.stem + "-raw")
    raw.mkdir()
    oracle, oracle_error = None, None
    report["oracle"] = {}
    host_error = None
    try:
        require_native_host(report["host"], args.target)
    except ValueError as error:
        host_error = str(error)
    try:
        if host_error:
            raise ValueError(host_error)
        oracle = configured_oracle(args.cache, args.target, lock, raw / 'oracle-profile',
                                   environment, report['oracle'], host=report["host"])
    except (OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        oracle, oracle_error = None, str(error)
        report["oracle"].update(status="not_run", error=oracle_error)
    product_command = args.product_command
    if product_command and not args.product_inputs and not args.controlled_probe:
        raise ValueError("Product execution requires independent --product-inputs provenance")
    if product_command:
        report["product_command"] = product_command
        # Bind local executable/launcher bytes; product provenance remains independent.
        report["product_launcher"] = identity(Path(product_command[0])) if Path(product_command[0]).is_file() else {"path": product_command[0], "exists": False}
    for case in cases:
        fixture = Path(case["fixture"])
        fixture = (args.suite.parent / fixture).resolve() if not fixture.is_absolute() else fixture.resolve()
        entry = {key: case[key] for key in ("id", "api", "option")}
        entry.update(platform=args.target, profile=lock["profile"], fixture=identity(fixture),
                     contract=case["contract"], normalizations=case.get("normalizations", []),
                     ranges=case.get("ranges", []), allowed=case.get("allowed", []),
                     event_orders=case.get("event_orders", []), stream_orders=case.get("stream_orders", []),
                     stream_json=case.get("stream_json", []))
        report["cases"].append(entry)
        directory = raw / case["id"]
        directory.mkdir()
        entry["oracle"] = observe([str(oracle), *lock["flags"], "{fixture}"], fixture, case, directory / "oracle", args.timeout, environment, args.max_output_bytes, proc_root) if oracle else {"status": "not_run", "error": oracle_error}
        if product_command and (not host_error or args.controlled_probe):
            entry["product"] = observe(product_command, fixture, case, directory / "product", args.timeout,
                                       environment, args.max_output_bytes, proc_root)
        else:
            entry["product"] = {"status": "not_run", "error": host_error or "No product command supplied"}
        statuses = [entry[side]["status"] for side in ("oracle", "product")]
        if "not_run" in statuses:
            entry["status"] = "not_run"
        elif "run_failed" in statuses:
            entry["status"] = "run_failed"
        else:
            try:
                entry.update(comparison(case, entry["oracle"], entry["product"], args.target))
            except (ValueError, KeyError, TypeError) as error:
                entry.update(status="mismatch", differences=["observation:" + str(error)])
        entry.setdefault("known_difference", case.get("known_difference") if entry["status"] == "mismatch" else None)
    statuses = {entry["status"] for entry in report["cases"]}
    report["status"] = next((state for state in ("run_failed", "mismatch", "not_run") if state in statuses), "pass")


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="action", required=True)
    acquisition = commands.add_parser("acquire", help="Offline verify by default; --fetch explicitly downloads originals")
    acquisition.add_argument("--target", action="append", choices=list(load(LOCK)["targets"]), required=True)
    acquisition.add_argument("--cache", type=Path, required=True)
    acquisition.add_argument("--report", type=Path, required=True)
    acquisition.add_argument("--fetch", action="store_true")
    acquisition.add_argument("--keyring", type=Path, help="Explicit locally trusted Node release keyring; no implicit keyserver")
    run = commands.add_parser("run", help="Execute unchanged fixtures on pinned Oracle and explicit product command")
    run.add_argument("--suite", type=Path, required=True)
    run.add_argument("--cache", type=Path, required=True)
    run.add_argument("--target", choices=list(load(LOCK)["targets"]), required=True)
    run.add_argument("--report", type=Path, required=True)
    run.add_argument("--product-command", type=json.loads, help='JSON argv array containing {fixture}; no shell')
    run.add_argument("--product-inputs", type=Path, help="Independent source/recipe/SDK/APE provenance document")
    run.add_argument("--acquisition-report", type=Path, help="Explicit archive/signature receipt for this lock")
    run.add_argument("--timeout", type=float, default=30)
    run.add_argument("--max-output-bytes", type=int, default=8 * 1024 * 1024, help="Combined raw stdout/stderr budget per execution")
    run.add_argument("--controlled-probe", action="store_true", help="Separate runner-boundary probe, never product support evidence")
    run.add_argument("--controlled-proc-root", type=Path, help="Linux controlled probe only: substitute the process observation filesystem")
    return result


def main():
    args = parser().parse_args()
    args.report = args.report.resolve()
    args.cache = args.cache.resolve()
    protected = [LOCK, args.cache / "SHASUMS256.txt", args.cache / "SHASUMS256.txt.sig"]
    protected.extend(args.cache / entry["archive"] for entry in load(LOCK)["targets"].values())
    protected.extend(getattr(args, name, None) for name in ("suite", "keyring", "product_inputs", "acquisition_report"))
    guard_evidence_outputs([args.report], [], roots=[args.cache], files=protected)
    if args.action == "run" and (not math.isfinite(args.timeout) or args.timeout <= 0 or args.max_output_bytes <= 0):
        raise SystemExit("Execution and output budgets must be positive")
    if args.report.exists():
        raise SystemExit("Refusing to overwrite original report")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema": "qaplet.node-oracle.v1", "action": args.action, "started_at": now(), "status": "failed"}
    try:
        if args.action == "acquire":
            acquire(args, report)
        else:
            differential(args, report)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
    report["finished_at"] = now()
    write_json(args.report, report)
    print(report["status"] + ": " + str(args.report))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
