# SPDX-License-Identifier: MIT
"""Record the actual process lifecycle around the sealed signal drivers."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

from workflow_support import write_json


def console_members():
    import ctypes
    from ctypes import wintypes

    query = ctypes.WinDLL('kernel32', use_last_error=True).GetConsoleProcessList
    query.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
    query.restype = wintypes.DWORD
    buffer = (wintypes.DWORD * 8)()
    count = query(buffer, len(buffer))
    if not 0 < count <= len(buffer):
        raise RuntimeError(f'Unexpected observed Console process count: {count}')
    return sorted(buffer[:count])


def observe(driver, run, command, report):
    windows = os.name == 'nt'
    owner = os.getpid()
    child = None
    process = {'owner_pid': owner}
    if windows:
        process['parent_pid'] = os.getppid()
        before = console_members()

    def launch(*argv, **options):
        nonlocal child
        if child is not None:
            raise RuntimeError('Signal driver launched more than one application')
        child = subprocess.Popen(*argv, **options)
        process['launched_pid'] = child.pid
        if windows:
            # The new process can attach after CreateProcess returns.
            deadline = time.monotonic() + 2
            members = console_members()
            while members == [owner] and child.poll() is None and time.monotonic() < deadline:
                time.sleep(0.001)
                members = console_members()
            process['console_pids_running'] = members
        return child

    # Only substitute the sealed driver's application launch reference. Both
    # drivers still own delivery, terminal handling and the primary wait.
    original = driver.subprocess
    driver.subprocess = SimpleNamespace(Popen=launch)
    try:
        result = run(command)
        if child is None:
            raise RuntimeError('The signal driver did not launch an application')
        process['exit_code'] = child.wait(timeout=5)
        process['reaped_pid'] = child.pid
        if windows:
            process['console_pids_before_running_after'] = [before, process.pop('console_pids_running'),
                                                            console_members()]
        else:
            process['pid_max'] = int(Path('/proc/sys/kernel/pid_max').read_text(encoding='ascii'))
            try:
                os.waitpid(child.pid, os.WNOHANG)
            except ChildProcessError:
                process['no_waitable_child'] = True
            else:
                raise RuntimeError('The Linux signal child remained waitable')
    finally:
        driver.subprocess = original
        if child is not None and child.poll() is None:
            child.kill()
            child.wait(timeout=5)
    write_json(report.with_name('process.json'), process)
    write_json(report, result)
    return result['status'] != 'pass'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--private', action='store_true')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if os.name == 'nt':
        if not args.private:
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            return subprocess.run([sys.executable, '-B', __file__, '--private', *sys.argv[1:]], startupinfo=startup,
                                  creationflags=subprocess.CREATE_NEW_CONSOLE, timeout=25).returncode
        import node_signals_console as driver

        directory = args.report.parent.resolve()
        directory.mkdir(parents=True)
        return observe(driver, lambda argv: driver.run(argv, directory, args.case), command, args.report)

    import node_tty_pty as driver

    args.report.parent.mkdir(parents=True)
    log = args.report.with_suffix('.terminal.log')
    return observe(driver, lambda argv: driver.run(argv, log, args.case), command, args.report)


if __name__ == '__main__':
    raise SystemExit(main())
