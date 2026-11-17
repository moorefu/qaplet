# SPDX-License-Identifier: MIT
"""One suspended child in an owned Job, using the existing Win64 fence ABI."""
import ctypes
from ctypes import wintypes as W
import msvcrt
import os
import subprocess
import time

from svc_job_windows import Accounting, Extended, Process, Startup


class StartupEx(ctypes.Structure):
    _fields_ = [('startup',Startup),('attributes',ctypes.c_void_p)]


class OwnedProcess:
    def __init__(self, argv, cwd, env, stdin, outputs=None):
        self.k = k = ctypes.WinDLL('kernel32', use_last_error=True)
        signatures = {
            'CreateJobObjectW': (W.HANDLE, [ctypes.c_void_p, W.LPCWSTR]),
            'SetInformationJobObject': (W.BOOL, [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD]),
            'QueryInformationJobObject': (W.BOOL, [W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.c_void_p]),
            'AssignProcessToJobObject': (W.BOOL, [W.HANDLE, W.HANDLE]),
            'IsProcessInJob': (W.BOOL, [W.HANDLE, W.HANDLE, ctypes.POINTER(W.BOOL)]),
            'InitializeProcThreadAttributeList': (W.BOOL, [ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.POINTER(ctypes.c_size_t)]),
            'UpdateProcThreadAttribute': (W.BOOL, [ctypes.c_void_p,W.DWORD,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_void_p]),
            'DeleteProcThreadAttributeList': (None,[ctypes.c_void_p]),
            'CreateProcessW': (W.BOOL, [W.LPCWSTR, W.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, W.BOOL,
                W.DWORD, ctypes.c_void_p, W.LPCWSTR, ctypes.POINTER(Startup), ctypes.POINTER(Process)]),
            'ResumeThread': (W.DWORD, [W.HANDLE]),
            'WaitForSingleObject': (W.DWORD, [W.HANDLE, W.DWORD]),
            'GetExitCodeProcess': (W.BOOL, [W.HANDLE, ctypes.POINTER(W.DWORD)]),
            'OpenProcess': (W.HANDLE,[W.DWORD,W.BOOL,W.DWORD]),
            'QueryFullProcessImageNameW': (W.BOOL,[W.HANDLE,W.DWORD,W.LPWSTR,ctypes.POINTER(W.DWORD)]),
            'TerminateJobObject': (W.BOOL, [W.HANDLE, W.UINT]),
            'TerminateProcess': (W.BOOL, [W.HANDLE, W.UINT]),
            'CloseHandle': (W.BOOL, [W.HANDLE]),
        }
        for name, (restype, argtypes) in signatures.items():
            getattr(k, name).restype, getattr(k, name).argtypes = restype, argtypes
        self.process = Process(); self.job = None; self.stdout = self.stderr = None
        self.facts = {'scope': 'owned non-breakaway Job', 'created_suspended': False, 'assigned_before_resume': False}
        reads, writes = [], []
        try:
            self.job = k.CreateJobObjectW(None, None); self.require(self.job)
            limits = Extended(); limits.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE; no breakaway.
            self.require(k.SetInformationJobObject(self.job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
            if not outputs:
                for _ in range(2):
                    read, write = os.pipe(); reads.append(read); writes.append(write)
            inherited = [stdin.fileno(), *([outputs[name].fileno() for name in ('stdout','stderr')] if outputs else writes)]
            startup = StartupEx(); startup.startup.cb = ctypes.sizeof(startup); startup.startup.flags = 0x100
            handles = (W.HANDLE*3)(*[msvcrt.get_osfhandle(fd) for fd in inherited])
            startup.startup.stdin, startup.startup.stdout, startup.startup.stderr = handles
            size = ctypes.c_size_t()
            k.InitializeProcThreadAttributeList(None,1,0,ctypes.byref(size))
            attributes = ctypes.create_string_buffer(size.value)
            startup.attributes = ctypes.addressof(attributes)
            self.require(k.InitializeProcThreadAttributeList(startup.attributes,1,0,ctypes.byref(size)))
            # The runner creates no reader threads until the suspended child is fenced.
            for fd in inherited: os.set_inheritable(fd, True)
            environment = ctypes.create_unicode_buffer('\0'.join(key+'='+value for key,value in sorted(env.items()))+'\0\0')
            try:
                self.require(k.UpdateProcThreadAttribute(startup.attributes,0,0x20002,handles,ctypes.sizeof(handles),None,None))
                self.require(k.CreateProcessW(str(argv[0]), ctypes.create_unicode_buffer(subprocess.list2cmdline(argv)),
                    None, None, True, 4 | 0x400 | 0x8000000 | 0x80000, environment, str(cwd), ctypes.byref(startup.startup), ctypes.byref(self.process)))
            finally:
                for fd in inherited: os.set_inheritable(fd, False)
                k.DeleteProcThreadAttributeList(startup.attributes)
            self.pid = self.process.pid; self.facts['created_suspended'] = True
            self.require(k.AssignProcessToJobObject(self.job, self.process.process))
            member = W.BOOL()
            self.require(k.IsProcessInJob(self.process.process,self.job,ctypes.byref(member)))
            self.require(member.value)
            self.facts['assigned_before_resume'] = True
            self.require(k.ResumeThread(self.process.thread) == 1)
            if reads:
                self.stdout, self.stderr = [os.fdopen(fd, 'rb', buffering=0) for fd in reads]; reads.clear()
        except BaseException:
            self.retire(); self.close()
            raise
        finally:
            for fd in reads + writes: os.close(fd)

    @staticmethod
    def require(ok):
        if not ok: raise ctypes.WinError(ctypes.get_last_error())

    def done(self):
        result = self.k.WaitForSingleObject(self.process.process, 0)
        self.require(result in (0, 258))
        return result == 0

    def wait(self, timeout=5):
        self.require(self.k.WaitForSingleObject(self.process.process, int(timeout*1000)) == 0)
        code = W.DWORD(); self.require(self.k.GetExitCodeProcess(self.process.process, ctypes.byref(code)))
        return code.value

    def retire(self):
        if self.job:
            self.facts['retained_processes_before_cleanup'] = self.live_descendants() if self.process.process and self.done() else 0
            self.facts['terminate_owned_job'] = bool(self.k.TerminateJobObject(self.job, 98))
        if self.process.process:
            if not self.facts.get('assigned_before_resume'):
                self.k.TerminateProcess(self.process.process, 98)
            self.k.WaitForSingleObject(self.process.process, 3000)
        if self.job:
            account = Accounting(); deadline = time.monotonic()+3
            while True:
                self.require(self.k.QueryInformationJobObject(self.job, 1, ctypes.byref(account), ctypes.sizeof(account), None))
                if not account.active or time.monotonic() >= deadline: break
                time.sleep(.01)
            self.facts['active_processes'] = account.active
            self.facts['complete'] = account.active == 0
        return self.facts

    def live_descendants(self):
        # Accounting may still include the already-signalled leader. Query the
        # owned Job's actual list, exclude that leader, and inspect waitable
        # handles. These PIDs come from the kernel fence, never from a guess;
        # membership is verified before observation and no PID is terminated.
        capacity = 16
        while True:
            buffer = ctypes.create_string_buffer(8+capacity*ctypes.sizeof(ctypes.c_size_t))
            if self.k.QueryInformationJobObject(self.job,3,buffer,len(buffer),None):
                break
            error = ctypes.get_last_error()
            if error != 234 or capacity >= 65536:
                raise ctypes.WinError(error)
            capacity *= 2
        count = (W.DWORD*2).from_buffer(buffer)[1]
        pids = (ctypes.c_size_t*count).from_buffer(buffer,8)
        self.facts['job_process_ids_before_cleanup'] = list(pids)
        self.facts['leader_pid'] = self.pid
        live = 0
        self.facts['live_job_members_before_cleanup'] = []
        for pid in pids:
            if pid == self.pid:
                continue
            handle = self.k.OpenProcess(0x100000|0x1000,False,pid)
            if not handle:
                if ctypes.get_last_error() == 87:  # Already retired.
                    continue
                self.require(handle)
            try:
                member = W.BOOL()
                self.require(self.k.IsProcessInJob(handle,self.job,ctypes.byref(member)))
                if member.value:
                    waited = self.k.WaitForSingleObject(handle,0)
                    self.require(waited in (0,258))
                    live += waited == 258
                    if waited == 258:
                        name = ctypes.create_unicode_buffer(32768); length = W.DWORD(len(name))
                        queried = self.k.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(length))
                        self.facts['live_job_members_before_cleanup'].append({'pid':pid,'image':name.value if queried else None})
            finally:
                self.require(self.k.CloseHandle(handle))
        return live

    def close(self):
        for handle in (self.process.thread, self.process.process, self.job):
            if handle: self.require(self.k.CloseHandle(handle))
        self.process = Process(); self.job = None
