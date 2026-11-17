#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Package-only C, truthful builtin shape and copied supply/instance queries."""
import hashlib
import json
import os
from pathlib import Path
import shutil

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    for name, source, symbols in (
        ('qaplet-capabilities-host', 'host-m3-capabilities.c', ()),
        ('qaplet-capabilities-faults', 'm3-capability-faults.c', ('malloc', 'calloc', 'realloc')),
        ('qaplet-query-retirement', 'm3-query-retirement.c', ()),
        ('qaplet-query-exit', 'm3-query-retirement.c', ('pthread_create',)),
    ):
        here = work / name
        (here / 'tmp').mkdir(parents=True)
        env = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                   BUILDLOG=str(output / (name + '.build-commands.log')))
        report.setdefault('capability_consumers', []).append({'source': identity(sdk / source),
            'archive': identity(sdk / 'lib/libqaplet.a'), 'include_directories': [str(sdk / 'include')],
            'private_headers': False, 'controlled_allocator_fixture': 'malloc' in symbols,
            'controlled_helper_exit_fixture': 'pthread_create' in symbols, 'wrapped_symbols': list(symbols)})
        run(report, directory, name + '-compile', [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', '-DSDK_STANDALONE',
            *(['-DQUERY_EXIT_GATE'] if 'pthread_create' in symbols else []),
            '-I' + str(sdk / 'include'), '-c', sdk / source, '-o', here / 'host.o'], args.compile_timeout, here, env)
        link_portable(args, report, directory, tree, helpers, name, [here / 'host.o', sdk / 'lib/libqaplet.a'],
            here / (name + '.com'), here, env, libraries=(*('-Wl,--wrap=' + s for s in symbols), '-lm', '-lpthread'))
        publish_ape(here, output, name, helpers, ape_helpers.source_cache(args.helper_source_cache.resolve(),
            consumption_purpose('build', args.controlled_probe)))
        report['artifacts'].append(audit(args, report, directory, tree, name, output))


def run_supplied(args, report, directory, output, loader, cli, modules):
    def execute(name, argv, expected=0, check=None, controlled=False, cwd=None, helper_exit=False):
        command, stdout, stderr = run(report, directory, name, argv, args.timeout, cwd=cwd, expected=None)
        passed = command['exit_code'] == expected and not command['timed_out']
        reason = ''
        if check:
            try:
                passed = bool(check(stdout, stderr)) and passed
            except (ValueError, KeyError, TypeError) as error:
                passed, reason = False, str(error)
        report['cases'].append({'case_id': name, 'required': True, 'status': 'pass' if passed else 'fail',
            'controlled_allocator_fixture': controlled, 'expected': {'exit_code': expected},
            'controlled_helper_exit_fixture': helper_exit,
            'actual': {'exit_code': command['exit_code'], 'stdout': stdout, 'stderr': stderr},
            'commands': [command], 'reason': reason, 'platform_scope': report['host']['os']})
        return stdout

    execute('04-package-c', [*loader, output / 'qaplet-capabilities-host.com', modules / 'node-builtin-discovery.mjs'],
        check=lambda out, err: 'capabilities and truthful Node module discovery: pass' in out and not err)
    execute('04-controlled-allocation', [*loader, output / 'qaplet-capabilities-faults.com', modules / 'node-builtin-allocation.mjs'],
        controlled=True, check=lambda out, err: 'cleanup and fresh Runtime: pass' in out and not err)
    execute('04-public-query-retirement', [*loader, output / 'qaplet-query-retirement.com'],
        check=lambda out, err: 'public capability cancellation:' in out and 'pass' in out)
    execute('04-controlled-query-exit', [*loader, output / 'qaplet-query-exit.com'], helper_exit=True,
        check=lambda out, err: 'controlled capability helper exit:' in out and 'pass' in out)
    raw = (modules.parent / 'compat/matrix.json').read_bytes()
    expected = {**json.loads(raw), 'matrix_sha256': hashlib.sha256(raw).hexdigest()}
    execute('04-cli-static', [*loader, cli, 'capabilities', '--json'],
        check=lambda out, err: json.loads(out) == expected and not err)
    # Relocated CLI consumes no source/matrix/npm/Node files at runtime.
    relocated = directory / '04-relocated'
    relocated.mkdir()
    local_cli = relocated / 'qaplet.com'
    shutil.copyfile(cli, local_cli)
    if os.name != 'nt':
        local_cli.chmod(local_cli.stat().st_mode | 0o111)
    report['relocated_cli'] = identity(local_cli)
    execute('04-cli-relocated', [*loader, local_cli, 'capabilities', '--json'], cwd=relocated,
        check=lambda out, err: json.loads(out) == expected and not err)
    for suffix, argv in (('no-json', ['capabilities']), ('extra', ['capabilities', '--json', 'extra']),
                         ('wrong', ['capabilities', '--text'])):
        execute('04-cli-' + suffix, [*loader, cli, *argv], 2, check=lambda out, err: not out and bool(err))
    for name in ('node-builtin-discovery.mjs', 'node-builtin-missing-observer.mjs', 'node-builtin-rejection.mjs', 'node-builtin-relative.mjs'):
        execute('04-cli-' + name, [*loader, cli, 'run', '--compat=node', modules / name],
            check=lambda out, err: not out and not err)
    execute('04-cli-default-absent', [*loader, cli, 'run', '--compat=node', modules / 'node-builtin-default-missing.mjs'],
        1, check=lambda out, err: not out and bool(err))
    execute('04-legacy-isolation', [*loader, cli, 'run', modules / 'node-builtin-discovery.mjs'],
        1, check=lambda out, err: not out and bool(err))
    # A same-name local package would execute a marker if incorrectly used as
    # a fallback for the known unprovided builtin. The fixture checks absence.
    fallback = directory / '04-fallback'
    package = fallback / 'node_modules/crypto'
    package.mkdir(parents=True)
    (package / 'package.json').write_text('{"type":"module","exports":"./index.mjs"}\n', encoding='utf-8')
    (package / 'index.mjs').write_text('globalThis.__qaplet_npm_fallback = true;\n', encoding='utf-8')
    entry = fallback / 'entry.mjs'
    shutil.copyfile(modules / 'node-builtin-rejection.mjs', entry)
    report['fallback_inputs'] = [identity(path) for path in sorted(fallback.rglob('*')) if path.is_file()]
    execute('04-known-unprovided-no-npm', [*loader, cli, 'run', '--compat=node', entry],
        check=lambda out, err: not out and not err)
    root = fallback / 'module'
    root.write_text('if (6 * 7 !== 42) throw new Error("root file");\n', encoding='utf-8')
    report['root_file_input'] = identity(root)
    execute('04-root-file-not-builtin', [*loader, cli, 'run', '--compat=node', root],
        check=lambda out, err: not out and not err)
