"""Actual Windows relay retirement, with release and retained-thread gates."""
import json
import os
import subprocess
import time

from build_ape import identity
from foundation import now


def append_cases(args, report, directory, artifact, help_bytes):
    for mode, name in (('1', 'released'), ('2', 'held')):
        work = directory / ('relay-retirement-' + name)
        work.mkdir()
        started, before = now(), time.monotonic()
        command = [str(artifact), '--help']
        timed_out = False
        process = subprocess.Popen(command, cwd=work, env=dict(os.environ, QAPLET_RELAY_RETIRE_FAULT=mode),
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = process.communicate(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            stdout, stderr = process.communicate()
        elapsed = time.monotonic() - before
        for filename, data in (('stdout.log', stdout), ('stderr.log', stderr)):
            (work / filename).write_bytes(data)
        trace = work / 'relay-retirement.ndjson'
        rows = [json.loads(line) for line in trace.read_text().splitlines()] if trace.is_file() else []
        operations = [row['operation'] for row in rows]
        waits = [row['value'] for row in rows if row['operation'] == 'relay-native-bounded-wait']
        passed = not timed_out and stdout == help_bytes and bool(waits) and all(0 < value <= 5000 for value in waits)
        passed = passed and 'relay-native-handle' in operations and 'relay-return-held' in operations
        if mode == '1':
            order = ('relay-native-handle', 'relay-native-bounded-wait', 'relay-return-released', 'relay-joined', 'relay-native-handle-closed')
            passed = passed and process.returncode == 0 and not stderr and all(value in operations for value in order)
            passed = passed and [operations.index(value) for value in order] == sorted(operations.index(value) for value in order)
            passed = passed and 'output-return-released' in operations
        else:
            passed = passed and process.returncode == 1 and b'interrupt relay retained' in stderr
            passed = passed and not any(value in operations for value in ('relay-return-released', 'relay-joined', 'relay-native-handle-closed'))
        observation = {'argv': command, 'cwd': str(work), 'started_at': started, 'finished_at': now(),
            'exit_code': process.returncode, 'timeout_seconds': args.timeout, 'timed_out': timed_out,
            'elapsed_seconds': elapsed, 'stdout_log': str(work / 'stdout.log'), 'stderr_log': str(work / 'stderr.log')}
        report['commands'].append(observation)
        report['cases'].append({'case_id': 'qaplet-cli.relay-retirement-' + name, 'required': True,
            'status': 'pass' if passed else 'fail', 'controlled_system_fixture': True, 'commands': [observation],
            'expected': {'exit_code': 0 if mode == '1' else 1, 'native_cleanup_complete': mode == '1'},
            'native_cleanup_complete': passed and mode == '1', 'native_retention_verified': passed and mode == '2',
            'trace': identity(trace) if trace.is_file() else None, 'observations': rows,
            'scope': 'Actual thread retirement and bounded retention; a negative case never claims cleanup success'})


def append_egress_cases(args, report, directory, artifact, help_bytes):
    import _winapi
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    pipe_info = kernel.GetNamedPipeInfo
    pipe_info.argtypes = [wintypes.HANDLE, *([ctypes.POINTER(wintypes.DWORD)] * 4)]
    pipe_info.restype = wintypes.BOOL
    cases = (
        ('ready-held-distinct', '3', False, True),
        ('ready-held-aliased', '3', True, True),
        ('relay-released-after-cutoff', '4', True, True),
        ('multichunk-deadline', '5', False, False),
        ('writer-return-held', '6', True, False),
    )
    retained = ('first-writer-joined', 'first-writer-native-handle-closed',
                'first-writer-ready-closed', 'first-writer-completion-closed', 'first-writer-record-freed')
    for name, mode, aliased, full in cases:
        work = directory / ('relay-egress-' + name)
        work.mkdir()
        read_fd = write_fd = duplicate = None
        filler = b''
        stdout_target, stderr_target = subprocess.PIPE, subprocess.PIPE
        if full or aliased:
            reader, writer = _winapi.CreatePipe(None, 4096)
            read_fd = msvcrt.open_osfhandle(reader, os.O_RDONLY | os.O_BINARY)
            write_fd = msvcrt.open_osfhandle(writer, os.O_WRONLY | os.O_BINARY)
            stdout_target = write_fd
            if full:
                capacity = wintypes.DWORD()
                if not pipe_info(writer, None, ctypes.byref(capacity), None, None):
                    raise ctypes.WinError(ctypes.get_last_error())
                assert 0 < capacity.value <= 65536
                filler = b'X' * capacity.value
                assert os.write(write_fd, filler) == len(filler)
            if aliased:
                duplicate = os.dup(write_fd)
                stderr_target = duplicate
        command = [str(artifact), *(['capabilities', '--json'] if mode == '5' else ['--help'])]
        started, before = now(), time.monotonic()
        timeout = min(args.timeout, 8)
        timed_out = False
        try:
            process = subprocess.Popen(command, cwd=work, env=dict(os.environ, QAPLET_RELAY_RETIRE_FAULT=mode),
                                       stdin=subprocess.DEVNULL, stdout=stdout_target, stderr=stderr_target)
        finally:
            for fd in (write_fd, duplicate):
                if fd is not None:
                    os.close(fd)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            stdout, stderr = process.communicate()
        elapsed = time.monotonic() - before
        if read_fd is not None:
            with os.fdopen(read_fd, 'rb') as reader:
                stdout = reader.read()
        stderr = stderr or b''
        for filename, data in (('stdout.log', stdout), ('stderr.log', stderr)):
            (work / filename).write_bytes(data)
        trace = work / 'relay-retirement.ndjson'
        rows = [json.loads(line) for line in trace.read_text().splitlines()] if trace.is_file() else []
        operations = [row['operation'] for row in rows]
        waits = [row['value'] for row in rows if row['operation'] == 'relay-native-bounded-wait']
        passed = not timed_out and process.returncode == 1 and bool(waits) and all(0 < w <= 5000 for w in waits)
        if mode != '4':
            passed = passed and 'relay-joined' not in operations and 'relay-native-handle-closed' not in operations
        if mode == '3':
            passed = passed and stdout == filler and 'first-writer-ready-held' in operations
            passed = passed and not any(event in operations for event in retained)
            passed = passed and 'stdout-write-entered' not in operations
            if aliased:
                passed = passed and operations.count('writer-entered') == 1
            else:
                passed = passed and b'interrupt relay retained' in stderr and b'Host output native cleanup incomplete' in stderr
        elif mode == '4':
            order = ('first-writer-delivery-timeout', 'relay-return-released', 'first-writer-joined',
                     'first-writer-native-handle-closed', 'first-writer-ready-closed',
                     'first-writer-completion-closed', 'first-writer-record-freed',
                     'relay-joined', 'relay-native-handle-closed')
            passed = passed and stdout == filler and all(event in operations for event in order)
            passed = passed and [operations.index(event) for event in order] == sorted(operations.index(event) for event in order)
            if passed:
                subsequent = rows[operations.index('relay-native-handle-closed') + 1:]
                delivery_waits = [row['value'] for row in subsequent if row['operation'] == 'writer-output-wait']
                passed = bool(delivery_waits) and all(w <= 250 for w in delivery_waits)
                passed = passed and any(row['operation'] == 'stderr-write-entered' for row in subsequent)
        elif mode == '5':
            sizes = [row['value'] for row in rows if row['operation'] == 'stdout-write-entered']
            passed = passed and 1 <= len(sizes) <= 2 and len(stdout) == sum(sizes)
            passed = passed and stdout.startswith(b'{"') and b'interrupt relay retained' in stderr
        else:
            passed = passed and stdout.startswith(help_bytes) and b'Host output native cleanup incomplete' in stdout
            passed = passed and 'first-writer-return-held' in operations
            passed = passed and not any(event in operations for event in retained)
        observation = {'argv': command, 'cwd': str(work), 'started_at': started, 'finished_at': now(),
            'exit_code': process.returncode, 'timeout_seconds': timeout, 'timed_out': timed_out,
            'elapsed_seconds': elapsed, 'stdout_log': str(work / 'stdout.log'), 'stderr_log': str(work / 'stderr.log')}
        report['commands'].append(observation)
        report['cases'].append({'case_id': 'qaplet-cli.relay-egress-' + name,
            'required': True, 'status': 'pass' if passed else 'fail', 'commands': [observation],
            'controlled_system_fixture': True, 'native_cleanup_complete': False,
            'stdout_prefilled_bytes': len(filler), 'stderr_is_duplicate_of_stdout': aliased,
            'trace': identity(trace) if trace.is_file() else None, 'observations': rows})
