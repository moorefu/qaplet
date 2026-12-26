#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Supply and run the staged M3 Actions acceptance lanes."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import zipfile

from build_ape import BuildError
import ci_preview
import ci_profiles
import clack_acceptance
import commander_acceptance
from core_gate import Evidence, interval, same
from foundation import command, host_facts
from input_lock import loader_inputs, component, consume_identity
import m3_abort_c
import m3_abort_engine_c
import m3_buffer_c
import m3_builtin_capabilities
import m3_typed_capabilities
import m3_checkpoint_c
import m3_cjs_controlled_c
import m3_cjs_interop_c
import m3_cjs_root_metadata
import m3_child_sdk_c
import m3_commander_host
import m3_exception_c
import m3_exit_finish
import exit_finish
import module_format
import public_json
import public_c_execution
import m3_files_c
import m3_sync_files_c
import m3_async_files_c
import m3_format_faults_c
import m3_groups
import m3_numeric_nan_profile
import m3_package_c
import m3_package_controlled_c
import m3_package_cache_files
import m3_module_format_os
import m3_path_url_c
import m3_path_url_cli
import m3_path_url_engine_c
import m3_process_diagnostics
import m3_event_c
import m3_process_view_c
import m3_signals_c
import m3_signals_cli
import m3_product_cli
import m3_readline_c
import m3_readline_terminal
import m3_resource_termination_c
import m3_relocated
import m3_stdio_c
import m3_stream_budget_c
import m3_stream_c
import m3_util_console_c
import m3_tty
from m2_native_matrix import validate_cycle
from m3_native_matrix import (CURRENT_CI_SCOPE, PLATFORM_SCOPE, Originals, TARGETS, catalog, current_ci_suites,
                             recorded_path, same_actual_leaf, verify_profile_probe, verify_signed_acquisition)
import node_clack
import node_oracle
from node_oracle import LOCK as ORACLE_LOCK, obtain
import npm_inputs
from sdk import check_package
from sdk_node_mixed import require_identity
from startup import check_ci_commit, ci_facts, measured_host, select_loader
from workflow_support import identity, parse_evidence_json, read_json, write_json


ROOT = Path(__file__).resolve().parents[1]
ARM_LOADER = 'ape-aarch64.elf'
PRODUCER = 'sdk/build.json'
ARCHIVE = 'sdk/artifacts/qaplet-sdk.zip'
CLI = 'sdk/artifacts/qaplet.com'
LOADER_MANIFEST = 'loaders/helpers.json'
BOOTSTRAP = 'startup/build-info.json'
LINEAGE = 'lineage.json'
CYCLE_TARGETS = ('linux-x64', 'linux-arm64', 'win-x64')
DARWIN_CYCLE_TARGETS = ('darwin-x64', 'darwin-arm64')
CYCLE_BUILD = 'm2-cycles/build.json'
CYCLE_ARTIFACT = 'm2-cycles/artifacts/qaplet-m2-cycles.com'
CYCLE_TIMEOUT = 300
PUBLIC_C = {m3_builtin_capabilities.SCOPE: m3_builtin_capabilities,
            m3_process_view_c.SCOPE: m3_process_view_c,
            m3_process_diagnostics.SCOPE: m3_process_diagnostics,
            m3_event_c.SDK_LISTENERS.scope: m3_event_c.SDK_LISTENERS,
            m3_event_c.WARNING_RETIREMENT.scope: m3_event_c.WARNING_RETIREMENT,
            m3_cjs_interop_c.SCOPE: m3_cjs_interop_c,
            m3_cjs_controlled_c.SCOPE: m3_cjs_controlled_c,
            m3_commander_host.SCOPE: m3_commander_host,
            'checkpoint-c': m3_checkpoint_c, m3_path_url_c.SCOPE: m3_path_url_c,
            m3_path_url_engine_c.SCOPE: m3_path_url_engine_c,
            module_format.SCOPE: module_format, public_json.SCOPE: public_json,
            exit_finish.SCOPE: exit_finish,
            m3_format_faults_c.SCOPE: m3_format_faults_c,
            m3_abort_c.SCOPE: m3_abort_c,
            m3_abort_engine_c.SCOPE: m3_abort_engine_c,
            m3_exception_c.SCOPE: m3_exception_c,
            m3_resource_termination_c.SCOPE: m3_resource_termination_c,
            m3_package_c.SCOPE: m3_package_c,
            m3_package_controlled_c.SCOPE: m3_package_controlled_c,
            m3_files_c.SCOPE: m3_files_c, m3_sync_files_c.SCOPE: m3_sync_files_c, m3_buffer_c.SCOPE: m3_buffer_c,
            m3_async_files_c.SCOPE: m3_async_files_c,
            m3_readline_c.SCOPE: m3_readline_c, m3_readline_terminal.SCOPE: m3_readline_terminal,
            m3_stream_c.SCOPE: m3_stream_c,
            m3_stream_budget_c.SCOPE: m3_stream_budget_c,
            m3_stdio_c.SCOPE: m3_stdio_c,
            m3_util_console_c.SCOPE: m3_util_console_c, m3_tty.SCOPE: m3_tty,
            public_c_execution.SCOPE: public_c_execution, m3_signals_c.SCOPE: m3_signals_c,
            m3_relocated.SCOPE: m3_relocated, m3_child_sdk_c.SCOPE: m3_child_sdk_c}
NATIVE_PUBLIC_CASES = {**PUBLIC_C, m3_product_cli.SCOPE: m3_product_cli,
                       m3_path_url_cli.SCOPE: m3_path_url_cli,
                       m3_package_cache_files.SCOPE: m3_package_cache_files,
                       m3_module_format_os.SCOPE: m3_module_format_os,
                       m3_cjs_root_metadata.SCOPE: m3_cjs_root_metadata}
SIGNED_CLIENTS = {item.SCOPE: item for item in (m3_signals_cli, m3_numeric_nan_profile, m3_typed_capabilities)}


def require(condition, text):
    if not condition:
        raise ValueError(text)


def supplier(supply, commit):
    require(re.fullmatch('[0-9a-f]{40}', commit), 'A full tested commit is required')
    report = read_json(supply / PRODUCER)
    require((report['report_kind'], report['scope'], report['status'], report['host']['os']) ==
            ('qaplet-sdk', 'build', 'pass', 'Linux'), 'A passing Ubuntu SDK producer is required')
    recipe = report['sdk_recipe']
    require(recipe['git_commit'] == commit and recipe['working_tree_dirty'] is False,
            'The supplied product must be built from the exact clean checkout')
    ci = ci_facts()
    check_ci_commit(report, {'ci': ci})
    if report['ci'] is not None:
        require(report['ci']['run_id'] == ci['run_id'], 'The Ubuntu supply came from a different workflow run')
    consume_identity(report, {})
    return report


def official_arm_loader():
    locked = component('cosmocc')
    return loader_inputs(locked)['bin/' + ARM_LOADER]


def seal(args):
    supply = args.supply.resolve()
    target = supply / LINEAGE
    require(not target.exists(), 'Use a fresh Ubuntu supply directory')
    sdk = supplier(supply, args.commit)
    check_package(sdk, supply / 'sdk/artifacts')
    cli, = [row for row in sdk['artifacts'] if row['name'] == 'qaplet']
    require(cli['audit']['status'] == 'pass', 'Missing audited product CLI')
    require_identity(supply / CLI, cli)
    require_identity(supply / ARCHIVE, sdk['package'])
    bootstrap = read_json(supply / BOOTSTRAP)
    require(bootstrap['report_kind'] == 'ape-build' and bootstrap['status'] == 'pass' and
            bootstrap['host']['os'] == 'Linux', 'A passing Ubuntu bootstrap producer is required')
    check_ci_commit(bootstrap, sdk)
    helpers = read_json(supply / LOADER_MANIFEST)
    require(helpers['report_kind'] == 'ape-loaders' and helpers['status'] == 'pass' and
            helpers['host']['os'] == 'Linux', 'A passing Ubuntu native loader bundle is required')
    check_ci_commit(helpers, sdk)
    for helper in helpers['helpers']:
        require_identity(supply / 'loaders' / helper['file'], helper)
    official = Path(sdk['native_toolchain']['original_tree']) / 'bin' / ARM_LOADER
    require_identity(official, official_arm_loader())
    output = supply / 'official-arm64' / ARM_LOADER
    output.parent.mkdir(exist_ok=False)
    shutil.copyfile(official, output)
    provider = Path(sdk['native_toolchain']['original_tree']).parent / 'archive.zip'
    record = {
        'schema': 'qaplet-m3-ci-supply.v1', 'status': 'pass', 'source': args.commit,
        'recipe': sdk['sdk_recipe']['sha256'], 'sdk': sdk['sdk']['sha256'],
        'workspace': str(ROOT),
        'supplier': identity(supply / PRODUCER), 'archive': identity(supply / ARCHIVE),
        'primary_artifacts': [identity(supply / CLI)],
        'provider_zip': require_identity(provider, sdk['toolchain']['archive']),
        'input_lock': identity(ROOT / 'toolchains/qaplet.lock.json'),
        'bootstrap': identity(supply / BOOTSTRAP), 'loaders': identity(supply / LOADER_MANIFEST),
        'official_arm_loader': identity(output), 'replay': {},
    }
    write_json(target, record)
    print(f'Sealed CI supply for {args.commit}')
    return 0


def replay_loader(options, report, supply):
    system, arch = options.expected_os, options.expected_arch
    loader = select_loader(options, report)
    if system == 'Linux' and arch == 'aarch64' and report['host']['page_size'] != 65536:
        path = supply / 'official-arm64' / ARM_LOADER
        report['loader'] = {**require_identity(path, official_arm_loader()), 'os': system, 'arch': arch,
                            'origin': 'unchanged official cosmocc loader'}
        path.chmod(path.stat().st_mode | 0o111)
        loader = [str(path)]
    return loader


def native_supply(args, report, output):
    supply = args.supply.resolve()
    sdk = supplier(supply, args.commit)
    lineage = read_json(supply / LINEAGE)
    require((lineage['schema'], lineage['status'], lineage['source'], lineage['recipe'], lineage['sdk']) ==
            ('qaplet-m3-ci-supply.v1', 'pass', args.commit, sdk['sdk_recipe']['sha256'], sdk['sdk']['sha256']),
            'The selected CI supply does not bind this SDK and tested commit')
    require_identity(ROOT / 'toolchains/qaplet.lock.json', lineage['input_lock'])
    for name, expected in ((PRODUCER, lineage['supplier']), (ARCHIVE, lineage['archive']),
                           (CLI, lineage['primary_artifacts'][0]), (BOOTSTRAP, lineage['bootstrap']),
                           (LOADER_MANIFEST, lineage['loaders']),
                           ('official-arm64/' + ARM_LOADER, lineage['official_arm_loader'])):
        require_identity(supply / name, expected)
    require_identity(supply / ARCHIVE, sdk['package'])
    cli, = [row for row in sdk['artifacts'] if row['name'] == 'qaplet']
    require(cli['audit']['status'] == 'pass', 'Missing audited product CLI')
    require_identity(supply / CLI, cli)
    system, arch = TARGETS[args.target]
    options = SimpleNamespace(expected_os=system, expected_arch=arch, runner_label=args.runner,
                              timeout=30, loader_dir=supply / 'loaders', loader_manifest=None)
    measured_host(options, report, output)
    loader = replay_loader(options, report, supply)
    report.update(lineage=identity(supply / LINEAGE), source=args.commit, recipe=lineage['recipe'], sdk=lineage['sdk'])
    return supply, lineage, loader


def build_public_c(args):
    supply = args.supply.resolve()
    producer = supplier(supply, args.commit)
    handoff = read_json(supply / LINEAGE)
    require((handoff['schema'], handoff['status'], handoff['source'], handoff['recipe'], handoff['sdk']) ==
            ('qaplet-m3-ci-supply.v1', 'pass', args.commit, producer['sdk_recipe']['sha256'], producer['sdk']['sha256']),
            'A matching sealed Ubuntu supply is required for package-external public C')
    require_identity(ROOT / 'toolchains/qaplet.lock.json', handoff['input_lock'])
    return PUBLIC_C[args.operation.removeprefix('build-')].build(args, producer, identity(supply / LINEAGE), handoff)


def verify_cycle_supply(supply, lineage, evidence, *, product_checkout=ROOT, original_supply=None):
    def original(name):
        path = supply / name
        record = identity(path)
        if original_supply is not None:
            record['path'] = str(original_supply / name)
        return record

    producer_id = original(PRODUCER)
    producer = evidence.json(producer_id)
    fixture_id = original(CYCLE_BUILD)
    fixture = evidence.report(fixture_id, 'qaplet-m2-cycles', {'build'})
    require(fixture['host']['os'] == 'Linux' and fixture['controlled_probe'] is False and
            fixture['producer_report'] == lineage['supplier'] and same(fixture['producer_report'], producer_id) and
            fixture['sdk'] == producer['sdk'] and fixture['sdk_recipe'] == producer['sdk_recipe'] and
            same(fixture['toolchain']['archive'], producer['toolchain']['archive']),
            'Historical C9 fixture differs from the exact sealed Ubuntu SDK producer')
    consume_identity(fixture, {})
    artifact = supply / CYCLE_ARTIFACT
    built, = fixture['artifacts']
    require(built['name'] == 'qaplet-m2-cycles' and built['audit']['status'] == 'pass' and
            evidence.resolve(built['path']) == artifact, 'The audited historical C9 APE is required')
    artifact_id = original(CYCLE_ARTIFACT)
    require(same(artifact_id, built), 'C9 APE SHA-256 or size differs')
    evidence.read(artifact_id)
    packing, = fixture['packing']
    require(same(packing['repacked_output'], artifact_id), 'The C9 repack output differs from the audited APE')
    evidence.read(packing['original_packer_output'])
    for record in built['audit']['maps']:
        evidence.read(record)
    for record in built['audit']['commands']:
        require(record['exit_code'] == 0 and record['timed_out'] is False, 'C9 APE audit command incomplete')
        for stream in ('stdout_log', 'stderr_log'):
            evidence.read(record[stream])

    external = PurePosixPath(fixture['external_directory'])
    expected = {row['file']: row for row in producer['sdk']['components']}
    from sdk_m2_cycles import cycle_sources, verify_cycle_sources
    expected.update(cycle_sources(product_checkout))
    retained = set()
    for row in fixture['compiler_inputs']:
        name = PurePosixPath(row['original']['path']).relative_to(external).as_posix()
        require(name not in retained and name in expected and same(row['original'], row['retained']) and
                same(row['retained'], expected[name]), 'C9 compiler input differs: ' + name)
        evidence.read(row['retained'])
        retained.add(name)
    require(retained == set(expected), 'C9 retained compiler inputs must include the complete SDK and both CPU archives')
    verify_cycle_sources(fixture, product_checkout)
    return producer_id, producer, fixture_id, artifact_id


def read_cycle_original(evidence, reference, path):
    require(reference['path'] == str(path) and (not isinstance(path, Path) or path.resolve() == path) and
            re.fullmatch('[0-9a-f]{64}', reference['sha256']) and type(reference['size_bytes']) is int,
            'Unbound C9 original: ' + path.name)
    return evidence.read(reference)


def verify_cycle_console(child, recorded, raw, work, launch, progress, evidence, *,
                         supervisor_prefix=None, timeout=CYCLE_TIMEOUT):
    argv_file, native_file = work / 'console-argv.json', work / 'console-command.json'
    native_stdout, native_stderr = work / 'conpty.stdout.log', work / 'conpty.stderr.log'
    stdout, stderr = raw / 'console-supervisor.stdout.log', raw / 'console-supervisor.stderr.log'
    input_file = work / 'input.bin'
    if supervisor_prefix is None:
        supervisor_prefix = [sys.executable, str(ROOT / 'scripts/sdk_m2_cycles.py')]
    supervisor = [*supervisor_prefix, 'console-child',
                  '--argv-file', str(argv_file), '--work', str(work), '--native-report', str(native_file),
                  '--timeout', str(timeout)]
    require(recorded['argv'] == supervisor and recorded['cwd'] == str(work) and
            recorded['stdout_log'] == str(stdout) and recorded['stderr_log'] == str(stderr) and
            type(recorded['timeout_seconds']) is int and recorded['timeout_seconds'] == timeout + 15,
            'C9 Windows supervisor command or raw paths differ')
    paths = (argv_file, native_file, input_file, stdout, stderr, native_stdout, native_stderr)
    originals = child['console_originals']
    require(originals.keys() == {path.name for path in paths}, 'Unbound C9 Windows console originals')
    data = {path: read_cycle_original(evidence, originals[path.name], path) for path in paths}
    require(json.loads(data[argv_file]) == launch and data[input_file] == b'I\0\xffN\n',
            'C9 Windows console argv file or mixed input differs')
    native = json.loads(data[native_file])
    require(native == child['native_command'] and native['argv'] == launch and native['cwd'] == str(work) and
            native['stdout_log'] == str(native_stdout) and native['stderr_log'] == str(native_stderr) and
            type(native['timeout_seconds']) is int and native['timeout_seconds'] == timeout and
            native['api'] == 'CreatePseudoConsole + CreateProcessW + ResizePseudoConsole (private fixture, no shell)' and
            native['resize_order_fixture'] is False and native['actions'] == [],
            'C9 Windows native ConPTY command differs from the original route')
    native_start, native_end = interval(native)
    supervisor_start, supervisor_end = interval(recorded)
    require(supervisor_start <= native_start <= native_end <= supervisor_end and
            type(native['exit_code']) is int and native['exit_code'] == 0 and
            native['timed_out'] is False and native['error'] is None and
            native['cleanup'].keys() == {'process_reaped', 'pseudoconsole_closed', 'handles_closed', 'reader_finished'} and
            all(value is True for value in native['cleanup'].values()),
            'C9 Windows native ConPTY cleanup or process outcome differs')
    require(data[stdout] == progress and not data[stderr] and not data[native_stderr],
            'C9 Windows supervisor progress or stderr differs')
    # Progress is written to a side file. ConPTY emits control sequences, including
    # the selected executable's window title and a final cursor-show sequence.
    csi = rb'(?:\x1b\[[0-?]*[ -/]*[@-~])*'
    title = rb'\x1b\]0;' + re.escape(launch[0].encode('utf-8')) + rb'(?:\x07|\x1b\\)'
    require(re.fullmatch(csi + title + csi + rb'\x1b\[\?25h', data[native_stdout]) is not None,
            'C9 Windows ConPTY stdout does not contain the selected APE terminal framing')


def run_legacy_cycles(args, report, output, supply, lineage, loader):
    original = PurePosixPath(lineage['supplier']['path']).parent.parent.as_posix()
    evidence = Evidence({'path_mappings': [{'source': original, 'root': supply}]}, output)
    try:
        producer_id, producer, fixture_id, artifact = verify_cycle_supply(supply, lineage, evidence)
        report.update(producer=producer_id, fixture=fixture_id, artifact=artifact, cycles={})
        system = report['host']['os']
        loader_dir = Path(loader[0]).parent if loader else supply / 'loaders'
        for mode, count in (('lifecycle', 1000), ('mixed', 100)):
            row = report['cycles'][mode] = {'status': 'fail', 'requested': count}
            result = output / (mode + '.json')
            try:
                argv = [sys.executable, ROOT / 'scripts/sdk_m2_cycles.py', 'run', '--producer', producer_id['path'],
                        '--supplied', supply / 'sdk/artifacts', '--fixture-producer', fixture_id['path'],
                        '--artifact', artifact['path'], '--mode', mode, '--requested', str(count),
                        '--loader-dir', loader_dir, '--expected-os', system,
                        '--expected-arch', report['host']['execution_arch'], '--runner-label', args.runner,
                        '--timeout', str(CYCLE_TIMEOUT), '--report', result]
                row['exit_code'] = invoke(argv, report)
                if result.is_file():
                    row['result'] = identity(result)
                require(row['exit_code'] == 0, 'The historical C9 ' + mode + ' command failed')
                require('result' in row, 'The historical C9 ' + mode + ' raw report is missing')
                child = evidence.report(row['result'], 'qaplet-m2-cycles', {'run'})
                require(child['ci'] is None and child['controlled_probe'] is False and child['host'] == report['host'] and
                        child['producer_report'] == producer_id and child['fixture_producer'] == fixture_id and
                        child['sdk'] == producer['sdk'] and child['sdk_recipe'] == producer['sdk_recipe'],
                        'C9 child host or SDK producer identity differs')
                if system == 'Windows':
                    require(not loader and child['loader'] == report['loader'] ==
                            {'status': 'not_applicable', 'route': 'Windows PE CreateProcess'} and
                            child.get('loader_manifest') is None, 'C9 Windows requires the native PE route')
                else:
                    keys = ('path', 'sha256', 'size_bytes', 'os', 'arch')
                    require(all(child['loader'][key] == report['loader'][key] for key in keys) and
                            child.get('loader_manifest') == (report.get('loader_manifest')
                            if loader_dir == supply / 'loaders' else None), 'C9 child used a different native loader')
                case, = child['cases']
                recorded = case['command']
                report_id = child['report_id']
                require(re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', report_id),
                        'Invalid C9 raw evidence directory ID')
                raw = output / 'evidence' / report_id
                work = raw / mode
                launch = [*loader, artifact['path'], '--' + mode, str(count)]
                if mode == 'mixed':
                    launch += [artifact['path'], loader[0] if loader else '-', str(work / 'input.bin')]
                probes = []
                if system == 'Darwin':
                    from evidence_m3_legacy_continuity import verify_darwin_host
                    probes = verify_darwin_host(evidence, report, child, str(ROOT), str(output),
                                                args.target, raw=str(raw))
                require(case['status'] == 'pass' and case['required'] is True and case['artifact'] == artifact and
                        child['commands'] == [*probes, recorded] and type(recorded['exit_code']) is int and
                        recorded['exit_code'] == 0 and recorded['timed_out'] is False,
                        'C9 child command differs from its own successful execution')
                progress = read_cycle_original(evidence, case['progress'], work / 'cycles-progress.ndjson')
                if system == 'Windows' and mode == 'mixed':
                    verify_cycle_console(child, recorded, raw, work, launch, progress, evidence)
                else:
                    logs = {key: raw / (mode + '.' + key + '.log') for key in ('stdout', 'stderr')}
                    require(recorded['argv'] == launch and recorded['cwd'] == str(work) and
                            recorded['timeout_seconds'] == CYCLE_TIMEOUT and
                            all(recorded[key + '_log'] == str(path) and path.resolve() == path for key, path in logs.items()),
                            'C9 child command or raw log paths differ from its own execution')
                    require(progress == evidence.read(recorded['stdout_log']), 'C9 authoritative progress differs from retained stdout')
                observed = validate_cycle(child, producer, evidence, mode, count)
                protocol = observed.get('fixture_protocol_version')
                require(type(protocol) is int and protocol == 9, 'C9 native evidence requires fixture protocol 9')
                require(observed['requested'] == count,
                        'C9 actual native command or requested count differs')
                child_start, child_end = interval(child)
                command_start, command_end = interval(recorded)
                require(child_start <= command_start <= command_end <= child_end,
                        'C9 command interval falls outside its child report')
                row.update(status='pass', observations=observed)
            except (AttributeError, BuildError, KeyError, OSError, TypeError, ValueError) as error:
                row['reason'] = str(error)
        require(all(row['status'] == 'pass' for row in report['cycles'].values()),
                'At least one historical C9 command or its raw evidence failed')
        report['status'] = 'pass'
    finally:
        report['evidence_index'] = list(evidence.index.values())


def windows_cli_contracts(output, cli):
    """Collect the SDK's Windows cases without launching a process or changing module globals."""
    import sdk_cli

    cases = {}

    def collect(args, report, directory, name, argv, code, expected, stderr=b"", **options):
        cases["qaplet-cli." + name] = (list(map(str, argv)), code, expected, stderr, options.get("null_stdin"))
        report["cases"].append({})  # check_child_channels annotates the controlled case.

    options = SimpleNamespace(timeout=30)
    sdk_cli.check_child_channels(options, {"cases": []}, output, [], cli, cli.parent / "qaplet-host.com",
                                 emit=collect, windows=True)
    sdk_cli.check_windows_null_stdin(options, {"cases": []}, output, cli, cli.parent / "sdk/modules", emit=collect)
    return cases


def check_console(records, output, cli):
    from m3_tty import BRIDGE, CONSOLE_LOGS, CONSOLE_MODES
    from sdk_cli import digest as stream_digest

    def completed(command, argv, code):
        return (command.get("argv") == argv and command.get("timed_out") is False
                and type(command.get("exit_code")) is int and command["exit_code"] == code)

    m3_groups.check_console(records)
    contracts = windows_cli_contracts(output, cli)
    fixture = cli.parent / "sdk/node-stdio/windows-cli.mjs"
    commands = []
    for case in records["cases"]:
        name = case["case_id"]
        if name.startswith("qaplet-cli."):
            argv, code, stdout, stderr, access = contracts[name]
            cwd = output / name.removeprefix("qaplet-cli.")
            command, = case["commands"]
            commands.append(command)
            require(completed(command, argv, code) and command["cwd"] == str(cwd)
                    and command["timeout_seconds"] == 30 and type(case["expected"]["exit_code"]) is int
                    and case["expected"]["exit_code"] == code and case["expected"]["stderr_contains"] is False,
                    "Wrong Windows CLI execution " + name)
            if access:
                require(case["stdin"] is None and case["native"]["stdin"] == "Windows NUL"
                        and case["native"]["access"] == access, "Wrong Windows CLI NUL access " + name)
            for stream, expected in (("stdout", stdout), ("stderr", stderr)):
                log = cwd / (stream + ".log")
                require(command[stream + "_log"] == str(log) and log.resolve().is_relative_to(output)
                        and log.read_bytes() == expected and stream_digest(expected) ==
                        case["actual"][stream] == case["expected"][stream], "Wrong Windows CLI output " + name)
            continue
        cwd = output / name
        trace = case["trace"]
        mode = name.rsplit("-", 1)[1]
        argv = [str(cli.resolve()), "run", "--compat=node", str(fixture.resolve()), "--", mode]
        require(case["cwd"] == str(cwd) and case["artifact"] == identity(cli)
                and case["fixtures"] == [identity(fixture)], "Wrong console CLI")
        if name.startswith("windows-console-"):
            original = parse_evidence_json((cwd / "console.json").read_bytes())
            screen = (cwd / "screen.bin").read_bytes()
            require(trace == original and completed(original, argv, 0) and completed(trace, argv, 0)
                    and original["supervisor_killed"] is False and original["terminal_restored"] is True
                    and original["borrower_usable"] is True and b"CLACK-BORROWER" in screen
                    and b"windows-cli-pass" in screen, "Failed private console " + name)
        else:
            gate = ["--input-gate"] if mode in ("menu", "destroy") else []
            bridge = [sys.executable, str((ROOT / BRIDGE).resolve()), *gate, *argv]
            state = parse_evidence_json((cwd / CONSOLE_MODES).read_bytes())
            before, active, after = state["before_raw_after"]
            restored = before == after == [503, 15, 15, 437, 1252] and all(
                type(x) is int for values in (before, after) for x in values)
            raw_observed = active is None and not gate or (
                isinstance(active, list) and len(active) == 5 and
                all(type(x) is int and 0 <= x <= 0xffffffff for x in active) and not active[0] & 7)
            cleanup = trace["cleanup"]
            stdout_log, stderr_log = (cwd / filename for filename in CONSOLE_LOGS)
            raw = stdout_log.read_bytes()
            title = b"\x1b]0;" + sys.executable.encode("utf-8")
            raw = raw.replace(title + b"\x07", b"").replace(title + b"\x1b\\", b"")
            raw = raw.replace(b"\x1b[?25h", b"").replace(b"\x1b[?25l", b"")
            require(completed(trace, bridge, 0) and completed(state, argv, 0) and restored and raw_observed
                    and trace["cwd"] == str(cwd) and trace["timeout_seconds"] == 18 and not trace["error"]
                    and cleanup.keys() == {"process_reaped", "pseudoconsole_closed", "handles_closed", "reader_finished"}
                    and all(value is True for value in cleanup.values()) and trace["stdout_log"] == str(stdout_log)
                    and trace["stderr_log"] == str(stderr_log) and not stderr_log.read_bytes()
                    and b"windows-cli-pass" in raw and b"tty:borrower" in raw, "Failed ConPTY CLI " + name)
    require(commands == records["commands"], "Wrong console commands")


def windows_console(args, output, supply, lineage, report):
    """Run the Windows CLI regressions on the same measured SDK as stdio-c."""
    from sdk_cli import check_windows_null_stdin, check_child_channels
    from sdk_node_stdio import windows_cli_streams

    report['status'] = 'fail'
    records = report['console_cli'] = {'cases': [], 'commands': []}
    root = (supply / CLI).parent
    sdk = supplier(supply, args.commit)
    check_package(sdk, root)
    host = root / 'qaplet-host.com'
    child, = [item for item in sdk['artifacts'] if item['name'] == 'qaplet-host']
    require(child['audit']['status'] == 'pass', 'Missing audited child host')
    require_identity(host, child)
    options = SimpleNamespace(timeout=30)
    check_child_channels(options, records, output, [], supply / CLI, host)
    require_identity(host, child)
    check_windows_null_stdin(options, records, output, supply / CLI, root / 'sdk/modules')
    records['cases'].extend(windows_cli_streams(output, supply / CLI, root / 'sdk/node-stdio/windows-cli.mjs'))
    require_identity(supply / CLI, lineage['primary_artifacts'][0])
    check_package(sdk, root, check_archive=False)
    check_console(records, output, supply / CLI)
    report['status'] = 'pass'


CRYPTO_APPS = ci_preview.APPS


def package_crypto(args):
    from qjb import pack
    from qjb_preview import compile_app

    require(CRYPTO_APPS and ci_preview.DIRECTORY, 'No M3 preview registered')
    preview, supply = args.preview, args.supply
    host = preview / 'app-host.com'
    shutil.copyfile(host, supply / host.name)
    for name in CRYPTO_APPS:
        entry = Path(name).stem
        bundle = supply / (entry + '.qjb')
        pack(ROOT / ci_preview.DIRECTORY, bundle, entry)
        compile_app(host, bundle, preview / name)
    manifest = supply / 'crypto.sha256'
    manifest.write_bytes(''.join(identity(preview / n)['sha256'] + '  ' + n + '\n'
                                 for n in (host.name, *CRYPTO_APPS)).encode('ascii'))
    print('sha256=' + identity(manifest)['sha256'])
    if os.environ.get('QAPLET_INSTALLER_REQUIRED') == 'true':
        tool = supply / 'installer.com'
        shutil.copyfile(preview / 'qaplet-one.com', tool)
        print('installer-sha256=' + identity(tool)['sha256'])


def crypto_preview(supply, loader, output, report):
    from qjb_preview import compile_app

    require(CRYPTO_APPS, 'No M3 preview registered')
    manifest = supply / 'crypto.sha256'
    require(identity(manifest)['sha256'] == os.environ.get('QAPLET_CRYPTO_SHA256'),
            'Wrong preview supply digest')
    apps = CRYPTO_APPS
    rows = manifest.read_text(encoding='ascii').splitlines()
    host = supply / 'app-host.com'
    checks = report['crypto_preview'] = {host.name: identity(host)}
    require(rows[:1] == [checks[host.name]['sha256'] + '  ' + host.name], 'Wrong preview Host')
    # The supplied Host and QJBs are immutable. Only logs and identities travel back.
    with tempfile.TemporaryDirectory(prefix='qaplet-preview-') as directory:
        for name in apps:
            app = Path(directory) / name
            compile_app(host, supply / app.with_suffix('.qjb').name, app)
            checks[name] = identity(app)
        require(rows == [checks[name]['sha256'] + '  ' + name for name in checks],
                'Missing, duplicate or changed preview application')
        for name in apps:
            app = Path(directory) / name
            app.chmod(app.stat().st_mode | 0o111)
            result, stdout, stderr = command([*loader, app], output, name, cwd=output)
            checks[name]['command'] = result
            require(not result['timed_out'] and result['exit_code'] == 0 and not stderr and
                    stdout.splitlines() == [apps[name]], 'Preview fixture failed: ' + name)
    if os.environ.get('QAPLET_INSTALLER_REQUIRED') == 'true':
        import installer_smoke
        report['installer'] = installer_smoke.consume(supply, os.environ['QAPLET_INSTALLER_SHA256'])


def run(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = {'schema': 'qaplet-m3-ci-lane.v1', 'status': 'fail', 'scope': args.lane,
              'formal_m3': False, 'target': args.target, 'host': host_facts(), 'ci': ci_facts(),
              'commands': [], 'invocations': []}
    try:
        require(args.lane != 'm2-darwin-c9' or args.target in DARWIN_CYCLE_TARGETS,
                'Supplemental C9 requires native Darwin x64 or ARM64')
        require(args.lane != 'm2-c9' or args.target in CYCLE_TARGETS,
                'Historical C9 CI runs on native Linux x64, Linux ARM64 and Windows x64')
        supply, lineage, loader = native_supply(args, report, output)
        if args.lane in NATIVE_PUBLIC_CASES or args.lane in SIGNED_CLIENTS:
            source_supply = recorded_path(lineage['supplier']['path']).parent.parent
            originals = Originals([str(source_supply) + '=' + supply.as_posix()])
            report['workspace'] = str(ROOT)
            if args.lane in (m3_tty.SCOPE, m3_readline_terminal.SCOPE, m3_package_cache_files.SCOPE,
                             m3_module_format_os.SCOPE, m3_cjs_root_metadata.SCOPE, m3_commander_host.SCOPE):
                NATIVE_PUBLIC_CASES[args.lane].run(args, output, supply, loader, report, lineage, originals)
            elif args.lane in SIGNED_CLIENTS:
                SIGNED_CLIENTS[args.lane].run(args, output, supply, loader, report, lineage, originals)
            else:
                case_inputs = (dict(oracle_cache=args.oracle_cache, oracle_receipt=args.oracle_receipt)
                               if args.lane == m3_process_diagnostics.SCOPE else {})
                NATIVE_PUBLIC_CASES[args.lane].run(output, supply, loader, report, lineage, originals, **case_inputs)
            if (args.lane == 'stdio-c' and args.target == 'win-x64'
                    and report['status'] == 'pass'):
                windows_console(args, output, supply, lineage, report)
            return int(report['status'] != 'pass')
        run_supplied(args, report, output, supply, lineage, loader)
    except (AttributeError, BuildError, IndexError, KeyError, OSError, TypeError, ValueError,
            npm_inputs.InputError, zipfile.BadZipFile) as error:
        report['reason'] = str(error)
    finally:
        write_json(output / 'lane.json', report)
        print(f'{args.target}: {args.lane}: {report["status"]}')
    return int(report['status'] != 'pass')


def run_supplied(args, report, output, supply, lineage, loader, *, group=None, handoff_name=LINEAGE):
    """Run and replay a selected lane against an already validated supply."""
    if args.lane in ('m2-c9', 'm2-darwin-c9'):
        run_legacy_cycles(args, report, output, supply, lineage, loader)
        return 0
    if args.lane in ('commander', 'clack'):
        application = run_commander if args.lane == 'commander' else run_clack
        application(args, report, output, supply, loader)
        return 0
    launch = ['--loader', *loader] if loader else []
    manifest = ['--loader-manifest', supply / LOADER_MANIFEST]
    oracle_launch = launch
    if report['host']['os'] == 'Darwin':
        launch = oracle_launch = [*launch, *manifest]
    elif args.target == 'linux-arm64' and report['host']['page_size'] == 65536:
        oracle_launch = [*launch, *manifest]
    loader_dir = Path(loader[0]).parent if loader else supply / 'loaders'
    common = ['--expected-os', report['host']['os'], '--expected-arch', report['host']['execution_arch'],
              '--runner-label', args.runner, '--loader-dir', loader_dir]
    child = {'startup': ['startup.py', 'run', *common, '--build-report', supply / BOOTSTRAP,
                         '--artifact-dir', supply / 'startup/artifacts', '--report', output / 'startup.json'],
             'legacy': ['sdk_legacy.py', 'run', *common, '--build-report', supply / PRODUCER,
                        '--artifact', supply / 'sdk/artifacts/qaplet-host.com', '--report', output / 'legacy.json'],
             'oracle': ['m3_native_matrix.py', 'oracle', '--target', args.target,
                        '--handoff', supply / handoff_name, '--cli', supply / CLI, *oracle_launch,
                        '--cache', args.oracle_cache, '--acquisition', args.oracle_receipt,
                        '--output-dir', output / 'oracle']}
    if args.lane in child:
        delta = getattr(args, "platform_delta", False)
        feedback_suites = None
        if args.lane == 'oracle':
            acquired = read_json(args.oracle_receipt)
            require(acquired['status'] == 'pass' and acquired['signature']['verification'] == 'verified' and
                    acquired['targets'][args.target]['status'] == 'verified', 'Signed Oracle input is required')
            if group is None:
                child['oracle'].append('--platform-delta' if delta else '--current-ci')
            else:
                groups = (group,) if isinstance(group, str) else group
                feedback_suites = sorted({suite for name in groups for suite in m3_groups.oracle_suites(name, args.target)})
                for suite in feedback_suites:
                    child['oracle'].extend(('--suite', suite))
        argv = child[args.lane]
        report['exit_code'] = invoke([sys.executable, ROOT / 'scripts' / argv[0], *argv[1:]], report)
        result = output / ('oracle/index.json' if args.lane == 'oracle' else args.lane + '.json')
        if args.lane == 'oracle' or report['exit_code'] == 0:
            receipt = read_json(result)
            report['result'] = identity(result)
            if args.lane == 'oracle':
                report['oracle_suites'] = receipt['suite_statuses']
                if feedback_suites is None:
                    suites = set(current_ci_suites(args.target, catalog(), delta=delta))
                    scope = PLATFORM_SCOPE if delta else CURRENT_CI_SCOPE
                else:
                    suites = set(feedback_suites)
                    scope = None
                    recorded = receipt['suites'].keys() & receipt['suite_statuses'].keys()
                    report['missing_suites'] = sorted(suites - recorded)
                require(receipt.get('scope') == scope and
                        set(receipt['suite_statuses']) == suites == set(receipt['suites']),
                        'Selected Oracle suite results incomplete' if group
                        else 'Current CI Oracle suite results incomplete')
                verify_oracle_lane(args, output, supply, lineage, acquired, result, report,
                                   feedback_suites=feedback_suites, handoff_name=handoff_name)
                require(receipt['suite_statuses'] == dict.fromkeys(suites, 'pass'),
                        'At least one complete Oracle suite retained a nonpassing case')
            else:
                require(receipt['status'] == 'pass', 'Missing successful underlying lane receipt')
                if loader:
                    require(all(receipt['loader'][key] == report['loader'][key] for key in ('path', 'sha256', 'size_bytes')),
                            'Underlying route used a different native loader')
            require(report['exit_code'] == 0, 'The child route did not complete successfully')
            if (args.lane == 'startup' and args.target in m3_groups.TARGETS
                    and (os.environ.get('QAPLET_CRYPTO_REQUIRED') == 'true'
                         or os.environ.get('QAPLET_INSTALLER_REQUIRED') == 'true'
                         or (supply / 'crypto.sha256').exists())):
                crypto_preview(supply, loader, output, report)
            report['status'] = 'pass'
    else:
        qualification = ci_profiles.workload('qualification_standard')
        extended = ci_profiles.workload('release_endurance')
        modes = {'lifecycle': (qualification.lifecycle_iterations, True, 1200),
                 'mixed': (qualification.mixed_iterations, True, 1200),
                 'full-mixed': (extended.mixed_iterations, False, 3600),
                 'soak': (extended.duration_seconds, False, 4500)}
        count, per_target, timeout = modes[args.lane]
        mode = 'mixed' if args.lane == 'full-mixed' else args.lane
        require(per_target or args.target in ('linux-x64', 'win-x64'), 'Full endurance runs on the x64 pair')
        args_endurance = supply / 'endurance/report.json'
        original = Path(lineage['supplier']['path']).parent.parent.as_posix()
        script = str(ROOT / 'scripts/sdk_node_endurance.py')
        role = ['--platform'] if per_target else []
        if group is not None:
            lifecycle, mixed = ci_profiles.workloads(args.development_profile)
            count = {'lifecycle': lifecycle, 'mixed': mixed}[args.lane]
            role = ['--development-profile', args.development_profile]
        result = output / 'run'
        result_path = result / 'report.json'
        execute = [sys.executable, script, 'run', '--producer', args_endurance, *launch, '--output-dir', result,
                   '--mode', mode, '--count', str(count), '--timeout', str(timeout), *role]
        replay = [sys.executable, script, 'verify-run', '--run', result_path, '--report', output / 'verified.json',
                  '--expect-source', args.commit, '--expect-handoff', report['lineage']['sha256'],
                  '--path-map', original + '=' + supply.as_posix()]
        if group is not None:
            replay.extend(role)
        for argv in (execute, replay):
            report['exit_code'] = invoke(argv, report)
            if report['exit_code']:
                break
        if report['exit_code'] == 0:
            verified = output / 'verified.json'
            receipt = read_json(verified)
            require(receipt['status'] == 'pass', 'Missing successful workload replay receipt')
            if group is not None:
                require(receipt['policy_version'] == args.policy_version and receipt['release_ready'] is False
                        and receipt['run'] == identity(result_path)
                        and all(receipt[key] == report[key] for key in ('source', 'recipe', 'sdk')),
                        'Development replay differs from the selected run or supply')
                report['workload'] = m3_groups.development_workload(args.development_profile, mode, receipt)
            else:
                require(receipt['mode'] == mode and (mode == 'soak' or receipt['count'] == count)
                        and read_json(result_path)['requested'] == count, 'Replayed workload differs')
                report['workload'] = dict(mode=mode, count=count, scope=receipt['scope'],
                                          measured_ms=receipt['measured_ms'])
            report.update(result=identity(verified), status='pass')


def invoke(argv, report):
    argv = list(map(str, argv))
    status = subprocess.run(argv, check=False).returncode
    report['invocations'].append({'argv': argv, 'exit_code': status})
    return status


def verify_application_inputs(args, report, supply):
    oracle_receipt, npm_receipt = args.oracle_receipt.resolve(), args.npm_receipt.resolve()
    report.update(oracle_acquisition=identity(oracle_receipt), npm_acquisition=identity(npm_receipt),
                  producer=identity(supply / PRODUCER), archive=identity(supply / ARCHIVE), product=identity(supply / CLI))
    acquired = read_json(oracle_receipt)
    producer_root = recorded_path(acquired['lock']['path']).parent.parent
    originals = Originals([f'{producer_root}={ROOT.as_posix()}'])
    m3_signals_cli.map_signed_originals(originals, oracle_receipt, args.oracle_cache)
    oracle_lock = read_json(ORACLE_LOCK)
    lock_ref = identity(ORACLE_LOCK)
    signed = {'lock': lock_ref, 'acquisition': {'signature': acquired['signature']}}
    require_identity(ORACLE_LOCK, acquired['lock'])
    selected = verify_signed_acquisition(originals, report['oracle_acquisition'], signed, oracle_lock,
                                         args.target, historical=False)
    oracle_entry = oracle_lock['targets'][args.target]
    require_identity(args.oracle_cache / oracle_entry['archive'], selected)

    npm = read_json(npm_receipt)
    npm_lock_sha = identity(npm_inputs.LOCK)['sha256']
    require(npm['schema_version'] == 1 and npm['status'] == 'pass' and npm['command'] == 'fetch'
            and npm['source_commit'] == args.commit and npm['lock']['sha256'] == npm_lock_sha,
            'The selected npm supply does not bind the exact lock and tested commit')
    npm_lock = npm_inputs.read_lock(npm_inputs.LOCK)
    checked_npm = {}
    npm_inputs.verify(npm_lock, args.npm_cache.resolve(), checked_npm)
    require(all(npm[key] == checked_npm[key] for key in ('packages', 'graph')), 'The original npm supply differs')

    return originals, oracle_lock, selected, checked_npm, npm_lock


def run_commander(args, report, output, supply, loader):
    originals, oracle_lock, selected, checked_npm, npm_lock = verify_application_inputs(args, report, supply)
    oracle_receipt = args.oracle_receipt.resolve()
    npm_lock_sha = identity(npm_inputs.LOCK)['sha256']
    oracle_entry = oracle_lock['targets'][args.target]
    result, raw = output / 'commander.json', output / 'commander-raw'
    launch = ['--loader', *loader] if loader else []
    argv = [sys.executable, ROOT / 'scripts/commander_acceptance.py', '--target', args.target, '--report', result,
            '--cli', supply / CLI, '--product-inputs', supply / PRODUCER, *launch,
            '--oracle-cache', args.oracle_cache, '--oracle-acquisition', oracle_receipt,
            '--npm-cache', args.npm_cache, '--retain-case-workspaces']
    report['exit_code'] = invoke(argv, report)
    report['result'] = identity(result)
    receipt = read_json(result)
    report['commander_status'] = receipt['status']
    require(report['exit_code'] == 0 and receipt['status'] == 'pass', 'The original Commander CLI differs or did not complete')
    for field, expected in (('product', report['product']), ('product_inputs', report['producer']),
                            ('acquisition', report['oracle_acquisition'])):
        require(receipt[field] == expected, f'Commander ran with a different {field}')
    expected_loader = identity(loader[0]) if loader else None
    require(receipt.get('loader') == expected_loader, 'Commander ran with a different native loader')
    require(receipt['sdk'] == {'recipe_id': report['recipe'], 'sha256': report['sdk']}, 'Commander used a different SDK')
    require(all(receipt['host'][key] == report['host'][key] for key in ('os', 'kernel', 'execution_arch', 'page_size')),
            'Commander host facts differ from the measured native runner')
    materialization = receipt['npm']['receipt']
    require(same_actual_leaf(originals.file(materialization), raw / 'npm-materialize.json'),
            'The npm materialization receipt differs')
    offline = read_json(raw / 'npm-materialize.json')
    require(receipt['npm']['exit_code'] == 0 and offline['status'] == 'pass' and offline['command'] == 'materialize'
            and offline['network'] == 'disabled' and offline['install_scripts'] == 'not_run'
            and offline['source_commit'] == args.commit and offline['lock']['sha256'] == npm_lock_sha
            and all(offline[key] == checked_npm[key] for key in ('packages', 'graph')),
            'The offline materialization does not match the original npm supply')
    npm_inputs.verify_materialized(raw / 'package-inputs', npm_lock, npm_lock_sha)

    oracle = receipt['oracle']
    require(same(oracle['archive'], selected), 'Commander used a different signed Node archive')
    originals.oracle_executable(oracle['archive'], oracle['executable'], oracle_entry)
    verify_profile_probe(originals, oracle, oracle_lock, args.target, raw / 'oracle-profile')
    node = [oracle['executable']['path'], *oracle_lock['flags']]
    product = [*loader, str(supply / CLI), 'run', '--compat=node']
    report['verified_cases'] = commander_acceptance.replay_cases(originals, receipt, raw, args.target, node, product, npm_lock)
    report['status'] = 'pass'


def run_clack(args, report, output, supply, loader):
    originals, oracle_lock, selected, checked_npm, npm_lock = verify_application_inputs(args, report, supply)
    work = output / 'wizard'
    argv = [sys.executable, ROOT / 'scripts/node_clack.py', '--ci-supply', '--supply', supply, '--work', work,
            '--npm-cache', args.npm_cache, '--oracle-cache', args.oracle_cache,
            '--oracle-acquisition', args.oracle_receipt.resolve()]
    result = work / 'clack.json'
    report['exit_code'] = invoke(argv, report)
    report['result'] = identity(result)
    receipt = read_json(result)
    report['clack_status'] = receipt['status']
    require(report['exit_code'] == 0 and receipt['status'] == 'pass',
            'The original Clack wizard differs or did not complete')
    for field, expected in (('cli', report['product']), ('sdk_report', report['producer']), ('sdk_zip', report['archive']),
                            ('source_commit', report['source']), ('sdk_recipe', report['recipe'])):
        require(receipt[field] == expected, f'Clack ran with a different {field}')
    require(receipt.get('loader') == (identity(loader[0]) if loader else None),
            'Clack ran with a different native loader')
    drivers = node_clack.driver_names(args.target)
    require(receipt['drivers'] == [identity(ROOT / 'scripts' / name) for name in drivers],
            'Clack driver originals differ from the checkout')
    oracle = receipt['oracle']
    require(oracle['acquisition'] == report['oracle_acquisition'] and oracle['target'] == args.target
            and oracle['flags'] == oracle_lock['flags'] and oracle['profile'] == oracle_lock['profile']
            and same(oracle['lock'], identity(ORACLE_LOCK)) and same(oracle['archive'], selected),
            'Clack used a different signed Node input')
    originals.oracle_executable(oracle['archive'], oracle['executable'], oracle_lock['targets'][args.target])
    verify_profile_probe(originals, oracle, oracle_lock, args.target, work / 'oracle-profile')
    lock_sha = identity(npm_inputs.LOCK)['sha256']
    for field, command in (('npm_inputs', 'materialize'), ('npm_replay', 'verify')):
        name = 'npm-inputs.json' if command == 'materialize' else 'npm-inputs-replayed.json'
        offline = read_json(clack_acceptance.original_file(originals, receipt[field], work / name))
        require(offline['status'] == 'pass' and offline['command'] == command and offline['network'] == 'disabled'
                and offline['install_scripts'] == 'not_run' and offline['source_commit'] == args.commit
                and offline['lock']['sha256'] == lock_sha
                and all(offline[key] == checked_npm[key] for key in ('packages', 'graph')),
                'Clack npm materialization differs from the original npm supply')
    fixture_dir = ROOT / 'tests/fixtures/node-clack'
    npm_inputs.verify_materialized(work / 'app', npm_lock, lock_sha,
                                   case_files={name: identity(fixture_dir / name) for name in clack_acceptance.FIXTURES})
    raw_node = [oracle['executable']['path'], *oracle_lock['flags']]
    product = [*loader, str(supply / CLI), 'run', '--compat=node']
    report['verified_cases'] = clack_acceptance.replay_cases(
        originals, receipt, work, args.target, raw_node, product, report['host'], ROOT)
    report['status'] = 'pass'


def oracle_evaluation(output, supply, lineage, acquired, receipt, cache, *, targeted):
    acquired_root = PurePosixPath(acquired['lock']['path']).parent.parent
    roots = {lineage['workspace'], str(acquired_root)}
    maps = [arg for source in sorted(roots) for arg in ('--path-map', source + '=' + ROOT.as_posix())]
    # A transported development supply may land at the exact producer path.
    # The version-keyed acquisition cache still moved to a target-keyed cache.
    if targeted or receipt.parent == supply / 'oracle':
        source_supply = recorded_path(lineage['supplier']['path']).parent.parent
        originals = Originals([f'{source_supply}={supply.as_posix()}'])
        m3_signals_cli.map_signed_originals(originals, receipt.resolve(), cache.resolve())
        maps = [arg for source, dest in originals.maps for arg in ('--path-map', f'{source}={dest}')] + maps
    return [sys.executable, ROOT / 'scripts/m3_native_matrix.py', 'evaluate', '--selection', output / 'selection.json',
            '--report', output / 'matrix.json', *maps]


def verify_oracle_lane(args, output, supply, lineage, acquired, index, report, *, feedback_suites=None, handoff_name=LINEAGE):
    selection = output / 'selection.json'
    verified = output / 'matrix.json'
    write_json(selection, {'schema': 'qaplet-m3-native-selection.v1', 'handoff': identity(supply / handoff_name),
                           'oracle_acquisition': identity(args.oracle_receipt),
                           'native': {args.target: {'oracle': identity(index)}}})
    relocated = recorded_path(lineage['supplier']['path']).parent.parent.as_posix() != supply.as_posix()
    argv = oracle_evaluation(output, supply, lineage, acquired, args.oracle_receipt,
                             args.oracle_cache, targeted=feedback_suites is not None or relocated)
    status = invoke(argv, report)
    result = read_json(verified)
    report['raw_replay'] = identity(verified)
    require(status == 1 and result['status'] == 'incomplete' and result['scope'] == 'ci-partial' and 'error' not in result,
            'Missing valid partial native matrix replay')
    row, = [row for row in result['native'] if row['target'] == args.target]
    inventory = catalog()
    delta = getattr(args, "platform_delta", False)
    selected = set(feedback_suites) if feedback_suites is not None else set(current_ci_suites(args.target, inventory, delta=delta))
    expected = {case_id for case_id, case in inventory['cases'].items()
                if args.target in case['applicable'] and case['route'] and case['route']['suite'] in selected
                and not case.get('c_route') and not case.get('native_route')}
    if feedback_suites is not None:
        m3_groups.check_observations(args.target, inventory, selected, row, report)
    unsettled = m3_exit_finish.UNSETTLED_CASE
    observed = row['oracle'].get('expected_differences', {}).get(unsettled)
    acceptance = m3_exit_finish.unsettled_acceptance(args.target, observed)
    differences = {unsettled: acceptance} if acceptance else {}
    policy = row['oracle'].get('unsettled_acceptance_policy')
    scope = None if feedback_suites is not None else PLATFORM_SCOPE if delta else CURRENT_CI_SCOPE
    require(not row.get('oracle_error') and row['oracle'].get('scope') == scope and
            not row['oracle']['errors'] and not row['cases']['nonpassing'] and
            row['cases'].get('accepted_differences', {}) == differences and
            (observed is None or (acceptance and policy == identity(ROOT / m3_exit_finish.UNSETTLED_POLICY))) and
            differences.keys() == expected & {unsettled} and
            expected and set(row['cases']['pass']) == expected - differences.keys(),
            'Native Oracle original replay did not reproduce all selected public contracts')
    suites = row['oracle']['replayed_suites']
    require(set(suites) == selected and all(
        cases and all(status == ('expected_difference' if suite == m3_exit_finish.SUITE and name in differences
                                 else 'pass') for name, status in cases.items())
        for suite, cases in suites.items()
    ), 'Native Oracle original replay did not reproduce every suite case')
    report['verified_cases'] = row['cases']['pass']
    if differences:
        report['accepted_differences'] = differences


def oracle_inputs(args):
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    lock = read_json(ORACLE_LOCK)
    key = lock['release_key']
    match = re.fullmatch(r'https://github\.com/nodejs/release-keys/blob/main/keys/[0-9A-F]{40}\.asc', key['source'])
    require(match, 'Expected an official Node release-key source')
    url = key['source'].replace('https://github.com/', 'https://raw.githubusercontent.com/').replace('/blob/main/', '/main/')
    armor = cache / key['source'].rsplit('/', 1)[-1]
    with obtain(url, armor, args.fetch, 65536) as candidate:
        raw = candidate.read_bytes()
        git_blob = hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        require(hashlib.sha256(raw).hexdigest() == key['sha256'] and git_blob == key['git_blob'],
                'Node release key differs from the pinned original')
    keyring = output / 'release-key.gpg'
    record, _, _ = command(['gpg', '--batch', '--dearmor', '--output', str(keyring), str(armor)], output, 'dearmor', 30)
    require(record['exit_code'] == 0 and keyring.is_file(), 'Node release-key conversion failed')
    write_json(output / 'release-key.json', {'source': key['source'], 'url': url, 'git_blob': git_blob,
                                             'key': identity(armor), 'keyring': identity(keyring), 'command': record})
    argv = [sys.executable, str(ROOT / 'scripts/node_oracle.py'), 'acquire', '--cache', str(cache),
            '--keyring', str(keyring), '--report', str(output / 'acquisition.json')]
    for target in getattr(args, 'targets', TARGETS):
        argv.extend(('--target', target))
    if args.fetch:
        argv.append('--fetch')
    return subprocess.run(argv, check=False).returncode


def lane_input_error(args):
    if args.lane in ('oracle', 'commander', 'clack', m3_tty.SCOPE, m3_signals_cli.SCOPE,
                     m3_readline_terminal.SCOPE, m3_numeric_nan_profile.SCOPE, m3_typed_capabilities.SCOPE,
                     m3_package_cache_files.SCOPE, m3_module_format_os.SCOPE, m3_cjs_root_metadata.SCOPE) and not (
            args.oracle_cache and args.oracle_receipt):
        return 'Oracle acceptance requires the fixed acquisition and archive cache'
    if args.lane == m3_signals_cli.SCOPE and args.target not in m3_signals_cli.BACKENDS:
        return 'System signal acceptance requires Linux or Windows x64'
    if args.lane == m3_typed_capabilities.SCOPE and not (args.typescript_receipt and args.typescript_archive):
        return 'Typed capability acceptance requires the fixed TypeScript acquisition and original archive'
    if args.lane == m3_commander_host.SCOPE and not args.npm_cache:
        return 'Commander Host requires the original offline npm archive cache'
    if args.lane in ('commander', 'clack') and not (args.npm_cache and args.npm_receipt):
        return 'Application acceptance requires the fixed npm acquisition and archive cache'
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    crypto = commands.add_parser('package-crypto')
    crypto.add_argument('--preview', type=Path, required=True)
    crypto.add_argument('--supply', type=Path, required=True)
    sealer = commands.add_parser('seal')
    public_builds = {f'build-{lane}': commands.add_parser(f'build-{lane}') for lane in PUBLIC_C}
    runner = commands.add_parser('run')
    acquisition = commands.add_parser('oracle-inputs')
    typescript = commands.add_parser('typescript-inputs')
    typescript.add_argument('--cache', type=Path, required=True)
    typescript.add_argument('--output', type=Path, required=True)
    typescript.add_argument('--fetch', action='store_true')
    acquisition.add_argument('--cache', type=Path, required=True)
    acquisition.add_argument('--output', type=Path, required=True)
    acquisition.add_argument('--fetch', action='store_true')
    for operation in (sealer, *public_builds.values(), runner):
        operation.add_argument('--supply', type=Path, required=True)
        operation.add_argument('--commit', required=True)
    runner.add_argument('--target', choices=TARGETS, required=True)
    runner.add_argument('--runner', required=True)
    runner.add_argument('--output', type=Path, required=True)
    runner.add_argument('--oracle-cache', type=Path)
    runner.add_argument('--oracle-receipt', type=Path)
    runner.add_argument('--typescript-receipt', type=Path)
    runner.add_argument('--typescript-archive', type=Path)
    runner.add_argument('--npm-cache', type=Path)
    runner.add_argument('--npm-receipt', type=Path)
    runner.add_argument('--lane', required=True,
                        choices=('startup', 'legacy', 'oracle', 'commander', 'clack', 'lifecycle', 'mixed', 'full-mixed', 'soak',
                                 'm2-c9', 'm2-darwin-c9', m3_signals_cli.SCOPE, m3_numeric_nan_profile.SCOPE, m3_typed_capabilities.SCOPE,
                                 *NATIVE_PUBLIC_CASES))
    args = parser.parse_args()
    if args.operation == 'run' and (error := lane_input_error(args)):
        parser.error(error)
    try:
        if args.operation in public_builds:
            return build_public_c(args)
        return {'package-crypto': package_crypto, 'seal': seal, 'run': run, 'oracle-inputs': oracle_inputs,
                'typescript-inputs': m3_typed_capabilities.acquire}[args.operation](args)
    except (BuildError, KeyError, OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    sys.exit(main())
