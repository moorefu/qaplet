#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Supplied CLI subprocess contracts and outside-source public SDK contrast."""
import argparse
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import uuid

import ape_helpers
from build_ape import BuildError, audit, identity, publish_ape, run
from sdk_link import link_portable
from foundation import ROOT, host_facts, now, sha256
from input_lock import consumption_purpose, same_content
from startup import ci_facts, measured_host, select_loader
from workflow_support import guard_evidence_outputs, write_evidence_report


def checked_artifacts(build, root):
    names = {"qaplet-cli-" + suffix for suffix in ("host", "output-observer", "relay-retirement", "posix-relay")}
    rows = build["artifacts"]
    if len(rows) != len(names) or {row["name"] for row in rows} != names:
        raise BuildError("Incomplete or duplicate CLI fixture inventory")
    selected = []
    for row in rows:
        name = row["name"] + ".com"
        path = root / name
        if (Path(row["path"]).name != name or path.is_symlink() or row["audit"]["status"] != "pass"
                or not same_content(identity(path), row)):
            raise BuildError("CLI consumer differs from audited Ubuntu producer: " + name)
        selected.append(dict(row, path=str(path.resolve())))
    return selected


def checked_build(producer, build, report, root):
    import sdk
    if (build["scope"] != "cli-build" or build["report_kind"] != "qaplet-sdk" or build["status"] != "pass"
            or build["host"]["os"] != "Linux" or build["cases"] or build["controlled_probe"] != producer["controlled_probe"]
            or not same_content(build["producer_report"], report["producer_report"])
            or any(build[key] != producer[key] for key in ("sdk", "sdk_recipe", "input_lock", "package"))):
        raise BuildError("CLI fixtures require the same audited Ubuntu SDK build")
    sdk.check_sdk_execution(producer, build, True)
    sdk.check_sdk_execution(producer, report, True)
    return checked_artifacts(build, root)


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    (work / "tmp").mkdir(parents=True)
    env = dict(os.environ, TMPDIR=str(work / "tmp"), SOURCE_DATE_EPOCH="0", LC_ALL="C", TZ="UTC",
               BUILDLOG=str(output / "qaplet-cli-host.build-commands.log"))
    report["external_cli_consumer"] = {"source": identity(sdk / "host-cli.c"),
        "include_directories": [str(sdk / "include")], "archive": identity(sdk / "lib/libqaplet.a"), "private_headers": False}
    run(report,directory,"cli-host-compile",[tree / "bin/cosmocc","-Os","-D_GNU_SOURCE","-DSDK_CLI_STANDALONE",
        "-I"+str(sdk / "include"),"-c",sdk / "host-cli.c","-o",work / "host.o"],args.compile_timeout,work,env)
    link_portable(args,report,directory,tree,helpers,"qaplet-cli-host",[work / "host.o",sdk / "lib/libqaplet.a"],
                  work / "qaplet-cli-host.com",work,env,libraries=("-lm","-lpthread"))
    publish_ape(work,output,"qaplet-cli-host",helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),
                consumption_purpose("build",args.controlled_probe)))
    report["artifacts"].append(audit(args,report,directory,tree,"qaplet-cli-host",output))
    observed=work/'output-observer';(observed/'tmp').mkdir(parents=True)
    env=dict(env,TMPDIR=str(observed/'tmp'),BUILDLOG=str(output/'qaplet-cli-output-observer.build-commands.log'))
    symbols=('WriteFile','GetOverlappedResult','CloseHandle','malloc','free','ExitProcess')
    report['controlled_cli_output']={'scope':'Controlled product-source CLI build, not a public SDK Host/private-drive API claim',
        'cli_source':identity(ROOT/'src/cli.c'),'observer_source':identity(sdk/'cli-output-observer.c'),'wrapped_symbols':list(symbols),'controlled_system_fixture':True}
    for source,name in ((ROOT/'src/cli.c','cli'),(sdk/'cli-output-observer.c','observer')):
        run(report,directory,'cli-output-'+name+'-compile',[tree/'bin/cosmocc','-Os','-I'+str(sdk/'include'),'-c',source,'-o',observed/(name+'.o')],args.compile_timeout,observed,env)
    link_portable(args,report,directory,tree,helpers,'qaplet-cli-output-observer',[observed/'cli.o',observed/'observer.o',sdk/'lib/libqaplet.a'],observed/'qaplet-cli-output-observer.com',observed,env,libraries=(*('-Wl,--wrap='+s for s in symbols),'-lm','-lpthread'))
    publish_ape(observed,output,'qaplet-cli-output-observer',helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,'qaplet-cli-output-observer',output))
    relay=work/'relay-retirement';(relay/'tmp').mkdir(parents=True)
    env=dict(env,TMPDIR=str(relay/'tmp'),BUILDLOG=str(output/'qaplet-cli-relay-retirement.build-commands.log'))
    symbols=('pthread_create','pthread_tryjoin_np','WaitForSingleObject','WaitForMultipleObjects',
             'DuplicateHandle','CloseHandle','CreateEvent','SetEvent','WriteFile','free')
    report['controlled_cli_relay']={'scope':'Actual product-source CLI with native thread-return gates',
        'cli_source':identity(ROOT/'src/cli.c'),'fixture_source':identity(sdk/'cli-relay-retirement.c'),
        'wrapped_symbols':list(symbols),'controlled_system_fixture':True}
    run(report,directory,'cli-relay-fixture-compile',[tree/'bin/cosmocc','-Os','-I'+str(sdk/'include'),'-c',sdk/'cli-relay-retirement.c','-o',relay/'fixture.o'],args.compile_timeout,relay,env)
    link_portable(args,report,directory,tree,helpers,'qaplet-cli-relay-retirement',[observed/'cli.o',relay/'fixture.o',sdk/'lib/libqaplet.a'],relay/'qaplet-cli-relay-retirement.com',relay,env,libraries=(*('-Wl,--wrap='+s for s in symbols),'-lm','-lpthread'))
    publish_ape(relay,output,'qaplet-cli-relay-retirement',helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,'qaplet-cli-relay-retirement',output))
    posix = work / "posix-relay"
    (posix / "tmp").mkdir(parents=True)
    name = "qaplet-cli-posix-relay"
    source = ROOT / "tests/native/cli_posix_relay.c"
    env = dict(env, TMPDIR=str(posix / "tmp"), BUILDLOG=str(output / (name + ".build-commands.log")))
    symbols = ("pthread_create", "pthread_tryjoin_np", "qaplet_destroy")
    report["controlled_posix_relay"] = dict(fixture=identity(source), cli=identity(ROOT / "src/cli.c"),
                                             wrapped_symbols=list(symbols), observations=[])
    run(report, directory, name + "-compile", [tree / "bin/cosmocc", "-Os", "-I" + str(sdk / "include"),
        "-c", source, "-o", posix / "gate.o"], args.compile_timeout, posix, env)
    link_portable(args, report, directory, tree, helpers, name,
                  [observed / "cli.o", posix / "gate.o", sdk / "lib/libqaplet.a"], posix / (name + ".com"),
                  posix, env, libraries=(*("-Wl,--wrap=" + s for s in symbols), "-lm", "-lpthread"))
    publish_ape(posix, output, name, helpers, ape_helpers.source_cache(args.helper_source_cache.resolve(),
                consumption_purpose("build", args.controlled_probe)))
    report["artifacts"].append(audit(args, report, directory, tree, name, output))


def check_posix_relay(report, directory, loader, fixture, entry):
    import time

    gate = report["controlled_posix_relay"]
    gate["artifact"] = identity(fixture)
    for mode in ("release", "hold"):
        start = time.monotonic()
        record, out, err = run(report, directory, "posix-relay-" + mode, [*loader, fixture, "run", entry],
                               12, environment=dict(os.environ, QAPLET_TEST_RELAY=mode), expected=1)
        elapsed = time.monotonic() - start
        lines = err.splitlines()
        busy = lines.count("busy")
        gate["observations"].append(dict(mode=mode, command=record, elapsed_seconds=elapsed, busy=busy))
        if mode == "release":
            passed = elapsed < 2 and lines == ["busy"] * busy + ["joined", "destroy", "qaplet: UNSETTLED_ENTRY"]
        else:
            # One final nonblocking check in finish() after the shared budget expires.
            # Allow process overhead, but reject a second full cleanup budget.
            passed = 4.9 <= elapsed < 8 and busy >= 3 and lines == ["busy"] * (busy - 1) + [
                "qaplet: UNSETTLED_ENTRY", "qaplet: native cleanup incomplete code=4", "busy",
                "qaplet: native cleanup incomplete (interrupt relay retained)"]
        if out or not 1 <= busy <= 20 or not passed or identity(fixture) != gate["artifact"]:
            raise BuildError("Controlled POSIX relay retirement differs: " + mode)
    gate["status"] = "pass"


def digest(data):
    return {"sha256":hashlib.sha256(data).hexdigest(),"size_bytes":len(data)}


def io_helpers():
    # Delivered operations may retain physical capacity until their helper joins.
    # Retry only atomic admission refusal, allowing the owner to collect first.
    return ("async function put(out,bytes){for(;;){try{return await out.write(bytes).promise}catch(e){if(e.code!==24||e.bytesWritten)throw e;await new Promise(resolve=>t.setImmediate(resolve))}}}"
            "async function take(input,n){for(;;){try{return await input.read(n).promise}catch(e){if(e.code!==24)throw e;await new Promise(resolve=>t.setImmediate(resolve))}}}")


def dual_channel_source(childargs, controlled_read=False):
    admission = ("let refused=0;function guarded(input){let first=true;return{read(n){if(first){first=false;refused++;throw Object.assign(Error('controlled atomic read refusal'),{code:24})}return input.read(n)}}}const inputs=[guarded(p.stdout),guarded(p.stderr)];"
                 if controlled_read else "const inputs=[p.stdout,p.stderr];")
    assertion = "if(refused!==2)throw Error('missing controlled refusal');" if controlled_read else ''
    return ("Promise.all([import('qaplet:process'),import('qaplet:stdio'),import('qaplet:timers')]).then(([{spawn},s,t])=>{" +
            io_helpers() + "const a=" + json.dumps(childargs) + ";const p=spawn(a[0],{argv:a});p.stdin.finish();" + admission +
            "async function drain(input,output){for(;;){const r=await take(input,4096);if(r.eof)break;await put(output,r.bytes)}}" +
            "Promise.all([drain(inputs[0],s.stdout),drain(inputs[1],s.stderr),p.exited]).then(v=>{" + assertion +
            "if(v[2].exitCode!==37)throw Error('child exit')});return 'ENTRY'})")


def execute(args, report, directory, name, argv, code, expected, stderr=b"", data=b"", pipes=False, error_contains=False,
            output_fault=None, null_stdin=False, drive_entry=False):
    work=directory/name;work.mkdir()
    if not null_stdin:(work/"stdin.bin").write_bytes(data)
    started=now(); timed_out=False; flags=[]; threads=[]; failure=None
    output=[bytearray(),bytearray()]
    if output_fault:
        readfd,writefd=os.pipe();os.close(readfd);previous=None
        options={"stdout":writefd} if output_fault=="broken" else {}
        if output_fault=="invalid" and os.name!="nt":options["preexec_fn"]=lambda:os.close(1)
        if output_fault=="invalid" and os.name=="nt":
            import ctypes
            kernel=ctypes.WinDLL("kernel32",use_last_error=True);kernel.GetStdHandle.restype=ctypes.c_void_p
            kernel.SetStdHandle.argtypes=[ctypes.c_uint32,ctypes.c_void_p]
            previous=kernel.GetStdHandle(-11)
            if not kernel.SetStdHandle(-11,None):raise OSError(ctypes.get_last_error(),"SetStdHandle(invalid fixture)")
        try:
            with (work/"stdin.bin").open("rb") as fi,(work/"stderr.log").open("wb") as fe:
                p=subprocess.Popen(list(map(str,argv)),cwd=work,stdin=fi,stderr=fe,**options)
                try:p.wait(timeout=args.timeout)
                except subprocess.TimeoutExpired:timed_out=True;p.kill();p.wait()
        finally:
            os.close(writefd)
            if previous is not None and not kernel.SetStdHandle(-11,previous):raise OSError("Restore Host stdout")
        stdout=b"";errors=(work/"stderr.log").read_bytes();native={"route":"actual "+output_fault+" final Host stdout"}
    elif pipes and os.name!="nt":
        import fcntl
        pairs=[os.pipe() for _ in range(3)]
        owned=[pairs[0][0],pairs[1][1],pairs[2][1]]
        flags=[fcntl.fcntl(fd,fcntl.F_GETFL) for fd in owned]
        def reader(fd,index):
            try:
                while True:
                    chunk=os.read(fd,4096)
                    if not chunk:break
                    output[index].extend(chunk)
            finally:os.close(fd)
        def writer():
            try:
                at=0
                while at<len(data):at+=os.write(pairs[0][1],data[at:])
            except BrokenPipeError:pass
            finally:os.close(pairs[0][1])
        p=subprocess.Popen(list(map(str,argv)),cwd=work,stdin=owned[0],stdout=owned[1],stderr=owned[2],start_new_session=True)
        threads=[threading.Thread(target=reader,args=(pairs[i][0],i-1)) for i in (1,2)]+[threading.Thread(target=writer)]
        for t in threads:t.start()
        try:p.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:timed_out=True;p.kill();p.wait()
        restored=[fcntl.fcntl(fd,fcntl.F_GETFL) for fd in owned]
        for fd in owned:os.close(fd)
        for t in threads:t.join(5)
        stdout,errors=map(bytes,output)
        native={"before_flags":flags,"restored_flags":restored,"full_flags_restored":flags==restored,
                "producer_and_readers_joined":all(not t.is_alive() for t in threads),"read_chunk_bytes":4096}
    elif pipes:
        with (open(os.devnull, null_stdin) if null_stdin else nullcontext(subprocess.PIPE)) as source:
            p=subprocess.Popen(list(map(str,argv)),cwd=work,stdin=source,
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               creationflags=subprocess.CREATE_NO_WINDOW if null_stdin else 0)
        try:stdout,errors=p.communicate(None if null_stdin else data,timeout=args.timeout)
        except subprocess.TimeoutExpired:timed_out=True;p.kill();stdout,errors=p.communicate()
        native={"route":"actual synchronous anonymous Windows pipes; SDK attachment remains unsupported"}
        if null_stdin:native.update(stdin="Windows NUL", access=null_stdin)
    else:
        with (work/"stdin.bin").open("rb") as fi,(work/"stdout.log").open("wb") as fo,(work/"stderr.log").open("wb") as fe:
            environment = None
            if drive_entry:
                # Exercise the drive elision even when the hosted checkout is on D:.
                if len(work.drive) != 2 or work.drive[1] != ":":
                    raise BuildError("Windows CLI drive regression needs a local drive")
                environment = dict(os.environ, COSMOSDRIVE=work.drive)
                entry = work / "entry.mjs"
                entry.write_bytes(b"import process from 'node:process'; import {fileURLToPath} from 'node:url';\n"
                                  b"process.stdout.write([process.cwd(),process.argv[1],fileURLToPath(import.meta.url),"
                                  b"process.execPath].join('\\n'));\n")
                expected = "\n".join(map(str, (work, entry, entry, argv[0]))).encode()
            p=subprocess.Popen(list(map(str,argv)),cwd=work,stdin=fi,stdout=fo,stderr=fe,
                               start_new_session=os.name!="nt",env=environment)
            try:p.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:timed_out=True;p.kill();p.wait()
        stdout=(work/"stdout.log").read_bytes();errors=(work/"stderr.log").read_bytes();native={"route":"actual synchronous regular files"}
    if drive_entry:
        native.update(COSMOSDRIVE=work.drive, entry=identity(entry))
    (work/"stdout.log").write_bytes(stdout);(work/"stderr.log").write_bytes(errors)
    command={"argv":list(map(str,argv)),"cwd":str(work),"started_at":started,"finished_at":now(),"exit_code":p.returncode,
        "timed_out":timed_out,"timeout_seconds":args.timeout,"stdout_log":str(work/"stdout.log"),"stderr_log":str(work/"stderr.log")}
    passed=not timed_out and p.returncode==code and stdout==expected and (stderr in errors if error_contains else errors==stderr)
    passed=passed and b"native cleanup incomplete" not in errors and b"standard stream restoration incomplete" not in errors
    if flags:passed=passed and native["full_flags_restored"] and native["producer_and_readers_joined"]
    report["commands"].append(command)
    report["cases"].append({"case_id":"qaplet-cli."+name,"required":True,"status":"pass" if passed else "fail",
        "commands":[command],"expected":{"exit_code":code,"stdout":digest(expected),"stderr":digest(stderr),"stderr_contains":error_contains},
        "actual":{"stdout":digest(stdout),"stderr":digest(errors)},"stdin":None if null_stdin else identity(work/"stdin.bin"),"native":native,
        "native_cleanup_complete":None if null_stdin else passed,
        "scope":"Actual supplied public CLI, exact raw bytes/status; timeout never proves cleanup"})


def check_child_channels(args, report, directory, loader, cli, host, *, emit=None, windows=None):
    emit = emit or execute
    if windows is None:
        windows = os.name == "nt"
    childargs=[str(host),"--m2-cli-emit"] if windows else [str(loader[0]),str(host),"--m2-cli-emit"]
    payload=bytes(range(256))*512
    for controlled_read in (False, True):
        source=dual_channel_source(childargs,controlled_read)
        emit(args,report,directory,"process-read-backpressure" if controlled_read else "process-dual-channel",[*loader,cli,"eval","--source",source],0,payload+b"ENTRY\n",payload)
        if controlled_read:report['cases'][-1]['controlled_application_refusal']='Each read adapter refuses once before delegation; actual supplied child/streams and exact bytes remain required'


def run_supplied(args, report, directory, artifacts, loader, cli, modules):
    import sdk
    host=artifacts/"qaplet-cli-host.com"; windows=os.name=="nt"
    before=[identity(path) for path in (host,cli)]
    if not windows:
        for path in (host, cli):
            mode = path.stat().st_mode
            if not mode & 0o111:
                path.chmod(mode | 0o111)
    expected=next(output for name,_,output in sdk.HOST_CASES if name=="m2-cli-results")
    execute(args,report,directory,"sdk-results",[*loader,host,"--m2-cli-results"],0,expected.encode())
    for name,arguments,code,stdout,stderr in sdk.CLI_CASES:
        execute(args,report,directory,name,[*loader,cli,*[s.replace("{modules}",str(modules)) for s in arguments]],code,
                stdout.encode(),stderr.encode(),error_contains=bool(stderr))
    execute(args,report,directory,"file-entry-copy",[*loader,cli,"eval","--source","import('qaplet:stdio').then(s=>{s.stdout.write(new Uint8Array([66,0,90]));return 'entry\\0中'})"],0,"B\0Zentry\0中\n".encode())
    data=bytes(range(256))*257
    put=io_helpers()
    source="Promise.all([import('qaplet:stdio'),import('qaplet:timers')]).then(([s,t])=>{"+put+"(async()=>{for(;;){let r=await take(s.stdin,65536);if(r.eof)break;await Promise.all([put(s.stdout,r.bytes),put(s.stderr,r.bytes)]);r.bytes.fill(7)}})();return 'ENTRY'})"
    execute(args,report,directory,"file-binary-background",[*loader,cli,"eval","--source",source],0,data+b"ENTRY\n",data,data)
    if not windows:execute(args,report,directory,"pipe-binary-background",[*loader,cli,"eval","--source",source],0,data+b"ENTRY\n",data,data,pipes=True)
    else:
        source="import('qaplet:stdio').then(s=>s.stdin===null&&s.stdout===null&&s.stderr===null)"
        execute(args,report,directory,"synchronous-pipes-unsupported",[cli,"eval","--source",source],0,b"true\n",pipes=True)
    execute(args,report,directory,"large-result-restored",[*loader,cli,"eval","--source","'X'.repeat(200000)"],0,b"X"*200000+b"\n",pipes=True)
    for fault in ("broken","invalid"):
        execute(args,report,directory,"final-output-"+fault,[*loader,cli,"eval","--source","'saved中🙂'"],1,b"",b"qaplet: code=30 IO_ERROR",error_contains=True,output_fault=fault)
    check_child_channels(args, report, directory, loader, cli, host)
    source="import('qaplet:process').then(({spawn})=>{try{spawn('qaplet-missing-explicit-path',{stdio:['ignore','ignore','ignore']})}catch(e){if(e.code===27&&e.errorDomain&&e.error)return 42;throw e}throw Error('missing refusal')})"
    execute(args,report,directory,"ordinary-process-error",[*loader,cli,"eval","--source",source],0,b"42\n")
    source="import('qaplet:timers').then(t=>{t.setImmediate(()=>{try{let a=[];for(;;)a.push(new Uint8Array(1048576))}catch(e){}});return 'ENTRY'})"
    execute(args,report,directory,"background-allocation",[*loader,cli,"eval","--source",source],1,b"",b"qaplet: code=11 MEMORY_LIMIT",error_contains=True)
    for mode in ("normal","error","budget","unicode"):
        work=directory/("terminal-"+mode);work.mkdir()
        argv=[*loader,host,"--m2-cli-terminal",cli,host,loader[0] if loader else "-",modules/"cli-terminal.mjs",mode]
        if windows:
            from m2_tty_terminal import conpty
            command,raw=conpty(argv,work,args.timeout)
            passed=command["exit_code"]==0 and not command["timed_out"] and not command["error"] and all(command["cleanup"].values())
        else:
            command,_,_=run(report,directory,"terminal-"+mode,argv,args.timeout,work,expected=None)
            passed=command["exit_code"]==0 and not command["timed_out"]
            raw=(work/"cli-pty.stdout.log").read_bytes() if (work/"cli-pty.stdout.log").is_file() else b""
        expected_error=b"qaplet: code=7 " if mode=="error" else b"qaplet: code=18 DISPATCH_LIMIT" if mode=="budget" else None
        passed=passed and (expected_error in raw if expected_error else b"qaplet: code=" not in raw)
        passed=passed and b"native cleanup incomplete" not in raw and b"standard stream restoration incomplete" not in raw
        startup_path=work/"cli-startup-codepages.json"
        startup_codepages=json.loads(startup_path.read_text()) if windows and startup_path.is_file() else None
        if windows:
            passed=passed and bool(startup_codepages and startup_codepages["input_before"]==startup_codepages["input_after"] and
                                   startup_codepages["output_before"]==startup_codepages["output_after"])
        record=work/"cli-terminal.ndjson";rows=[json.loads(line) for line in record.read_text().splitlines()] if record.is_file() else []
        groups={stage:[{k:v for k,v in row.items() if k!="stage"} for row in rows if row["stage"]==stage] for stage in ("before","modified","restored")}
        restored=len(rows)==9 and groups["before"]==groups["restored"] and groups["before"]!=groups["modified"]
        codepage=None
        if mode=="unicode":
            raw=raw if windows else (work/"cli-pty.stdout.log").read_bytes()
            passed=passed and "A中🙂Z".encode() in raw
            if windows:
                path=work/"cli-codepage.json";codepage=json.loads(path.read_text()) if path.is_file() else None
                passed=passed and bool(codepage and codepage["requested"]==437 and codepage["after"]==437 and codepage["restored"]==codepage["before"])
        marker=work/"cli-terminal-result.txt";status=work/"cli-child-status.json"
        passed=passed and restored and marker.is_file() and status.is_file()
        report["commands"].append(command) if windows else None
        report["cases"].append({"case_id":"qaplet-cli.terminal-"+mode,"required":True,"status":"pass" if passed else "fail",
            "commands":[command],"terminal_readback":identity(record) if record.is_file() else None,"rows":rows,
            "full_modes_and_flags_restored":restored,"codepage":codepage,"child_status":json.loads(status.read_text()) if status.is_file() else None,
            "startup_observations":identity(work/"cli-startup.ndjson") if (work/"cli-startup.ndjson").is_file() else None,
            "startup_scope":"Native inherited Console readback across --version, before any SDK Runtime" if windows else None,
            "startup_codepages":startup_codepages,
            "native_cleanup_complete":bool(passed),"scope":"Initial C prelease; first JS snapshot; released/restored old group; independent raw/VT facades; true CLI child exit; native readback; no signal claim"})
    if before!=[identity(path) for path in (host,cli)]:raise BuildError("Supplied CLI/Host bytes changed")
    if windows:
        from m2_cli_output import append_cases
        append_cases(args,report,directory,cli,artifacts/'qaplet-cli-output-observer.com')
        from m2_cli_relay import append_cases as relay_cases
        help_bytes=next(stdout.encode() for name,_,_,stdout,_ in sdk.CLI_CASES if name=='help')
        relay_cases(args,report,directory,artifacts/'qaplet-cli-relay-retirement.com',help_bytes)
    elif report["scope"] == "cli-consume":
        check_posix_relay(report, directory, loader, artifacts / "qaplet-cli-posix-relay.com",
                          modules / "cli-unsettled.mjs")
    record_supplied_cli(report, cli)


def check_windows_null_stdin(args, report, directory, cli, modules, *, emit=None):
    emit = emit or execute
    discovery = [cli, "run", "--compat=node", modules / "node-builtin-discovery.mjs"]
    emit(args, report, directory, "node-null-stdin-write-only", discovery,
            1, b"", b"qaplet: code=6 UNSUPPORTED\n", pipes=True, null_stdin="wb")
    emit(args, report, directory, "node-null-stdin-readable", discovery,
            0, b"", pipes=True, null_stdin="rb")
    emit(args, report, directory, "node-null-stdin-eof",
            [cli, "run", "--compat=node", modules.parent / "node-stdio/windows-cli.mjs", "--", "eof"],
            0, b"windows-cli-pass\n", pipes=True, null_stdin="rb")


def run_windows_cli_diagnostics(args, report, directory, artifacts, cli, modules):
    import sdk
    from m2_cli_relay import append_egress_cases

    if report["host"]["os"] != "Windows":
        raise BuildError("CLI diagnostics require native Windows")
    relay = artifacts / "qaplet-cli-relay-retirement.com"
    before = [identity(path) for path in (cli, relay)]
    if before[1] not in report["artifacts"]:
        raise BuildError("Audited Ubuntu CLI relay fixture required")
    check_windows_null_stdin(args, report, directory, cli, modules)
    help_bytes = next(stdout.encode() for name, _, _, stdout, _ in sdk.CLI_CASES if name == "help")
    append_egress_cases(args, report, directory, relay, help_bytes)
    execute(args, report, directory, "node-implicit-drive",
            [cli, "run", "--compat=node", "entry.mjs"], 0, b"", drive_entry=True)
    if before != [identity(path) for path in (cli, relay)]:
        raise BuildError("Supplied CLI/relay fixture bytes changed")
    record_supplied_cli(report, cli)


def record_supplied_cli(report, cli):
    report["cli_artifact"]=identity(cli)
    report["actual_parent_imports"]=[{"module":name,**identity(Path(module.__file__).resolve())} for name,module in sorted(sys.modules.items())
        if getattr(module,"__file__",None) and Path(module.__file__).is_file() and Path(module.__file__).resolve().parent==Path(__file__).resolve().parent]
    report["child_dynamic_imports"]="unknown; static recipe is an over-approximation, not a child import trace"


def main():
    import sdk
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", nargs="?", choices=("run",), default="run")
    p.add_argument("--windows-cli-diagnostics", action="store_true",
                   help="Run only the Windows CLI diagnostics with their own report")
    for key in ("producer","consumer","supplied-host","artifact-dir","report"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--loader-dir",type=Path);p.add_argument("--loader-manifest",type=Path)
    p.add_argument("--expected-os");p.add_argument("--expected-arch");p.add_argument("--runner-label",default="local")
    p.add_argument("--timeout",type=int,default=30);args=p.parse_args()
    directory=args.report.resolve().parent/"evidence"/str(uuid.uuid4())
    guard_evidence_outputs([args.report,directory],[args.producer,args.consumer,args.loader_manifest],[args.artifact_dir,args.supplied_host.parent])
    directory.mkdir(parents=True)
    producer=json.loads(args.producer.read_text(encoding="utf-8"));consumer=json.loads(args.consumer.read_text(encoding="utf-8"))
    scope = "windows-cli-diagnostics" if args.windows_cli_diagnostics else "run"
    report={"schema_version":1,"report_kind":"qaplet-sdk-cli","scope":scope,"status":"not_run","started_at":now(),"ci":ci_facts(),
        "host":host_facts(),"cases":[],"commands":[],"artifacts":[],"sdk":producer["sdk"],"sdk_recipe":producer["sdk_recipe"],
        "producer_report":identity(args.producer),"consumer_report":identity(args.consumer)}
    try:
        if producer["status"]!="pass" or consumer["status"]!="pass":raise BuildError("Successful Ubuntu SDK and external CLI consumer required")
        sdk.check_package(producer,args.supplied_host.parent.resolve())
        if consumer.get("scope") == "cli-build":
            rows = checked_build(producer, consumer, report, args.artifact_dir)
            report["artifacts"] = [{k: row[k] for k in ("path", "sha256", "size_bytes")} for row in rows]
        else:
            if consumer.get("scope") != "cli-consume":
                raise BuildError("Expected CLI build or original combined CLI consumer")
            for artifact in consumer["artifacts"]:
                path=args.artifact_dir/Path(artifact["path"]).name
                if sha256(path)!=artifact["sha256"] or artifact["audit"]["status"]!="pass":raise BuildError("CLI consumer differs from audited Ubuntu producer")
                report["artifacts"].append(identity(path))
        measured_host(args,report,directory);loader=select_loader(args,report)
        supplied = args.supplied_host.parent.resolve()
        artifacts = args.artifact_dir.resolve()
        cli, modules = supplied / "qaplet.com", supplied / "sdk/modules"
        if args.windows_cli_diagnostics:
            run_windows_cli_diagnostics(args, report, directory, artifacts, cli, modules)
            reason = "Actual supplied Windows CLI Node NUL access and EOF, controlled relay egress and default drive paths"
        else:
            run_supplied(args, report, directory, artifacts, loader, cli, modules)
            reason = "Actual supplied CLI and public SDK contrast; signal/cleanup-budget specialty deferred to ticket 22"
        if consumer["scope"] == "cli-build":
            checked_build(producer, consumer, report, args.artifact_dir)
            if identity(args.consumer) != report["consumer_report"]:
                raise BuildError("Supplied CLI build changed during execution")
        report.update(status="pass" if report["cases"] and all(c["status"]=="pass" for c in report["cases"]) else "fail", reason=reason)
    except (BuildError,OSError,ValueError,KeyError) as error:report.update(status="fail",reason=str(error))
    report["finished_at"]=now();write_evidence_report(args.report,report)
    print(json.dumps({"status":report["status"],"report":str(args.report),"reason":report["reason"]}));return report["status"]!="pass"


if __name__=="__main__":sys.exit(main())
