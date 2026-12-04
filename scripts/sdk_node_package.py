#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile and execute sealed public-C package resolver consumers."""
import os

import ape_helpers
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case


HOST = 'qaplet-node-package-host'
FAULT_HOST = 'qaplet-node-package-fault'
MODES = ('cache', 'isolation', 'arguments', 'esm-held', 'esm-selection', 'esm-selection-held',
         'count', 'json', 'metadata', 'resolver-count', 'legacy-held', 'resolver-byte', 'native',
         'cached-miss', 'lookup-paths', 'retention', 'pending', 'stop', 'held')


def compile_host(args, report, directory, tree, helpers, sdk, work, output, name, probe, boundary):
    here = work / name
    (here / 'tmp').mkdir(parents=True)
    environment = dict(os.environ, TMPDIR=str(here / 'tmp'), SOURCE_DATE_EPOCH='0', LC_ALL='C', TZ='UTC',
                       BUILDLOG=str(output / f'{name}.build-commands.log'))
    source, include, archive = sdk / 'host-node-package.c', sdk / 'include', sdk / 'lib/libqaplet.a'
    obj, image = here / 'host.o', here / f'{name}.com'
    report.setdefault('node_package_consumers', []).append(dict(
        source=identity(source), archive=identity(archive), include_directories=[str(include)],
        private_headers=False, **boundary))
    define = ['-DPACKAGE_ALLOCATOR_PROBE'] if probe else []
    run(report, directory, name + '-compile',
        [tree / 'bin/cosmocc', '-Os', '-D_GNU_SOURCE', *define, '-I' + str(include), '-c', source, '-o', obj],
        args.compile_timeout, here, environment)
    wrappers = ['-Wl,--wrap=calloc'] if probe else []
    link_portable(args, report, directory, tree, helpers, name, [obj, archive], image, here, environment,
                  libraries=(*wrappers, '-lm', '-lpthread'))
    helper_source = ape_helpers.source_cache(args.helper_source_cache.resolve(),
                                             consumption_purpose('build', args.controlled_probe))
    publish_ape(here, output, name, helpers, helper_source)
    report['artifacts'].append(audit(args, report, directory, tree, name, output))


def compile_ordinary(args, report, directory, tree, helpers, sdk, work, output):
    compile_host(args, report, directory, tree, helpers, sdk, work, output, HOST, False, {'wrapped_symbols': []})


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    for name, probe in ((HOST, False), (FAULT_HOST, True)):
        compile_host(args, report, directory, tree, helpers, sdk, work, output, name, probe,
                     {'controlled_allocator_probe': probe})


def run_supplied(args, report, directory, output, loader, fixtures):
    for name, modes, controlled in ((HOST, MODES, False), (FAULT_HOST, ('fault', 'esm-selection-fault'), True)):
        for mode in modes:
            fixture = directory / ('fixture-' + mode)
            fixture.mkdir()
            regular_case(report, directory, '13-c-' + mode, [*loader, output / f'{name}.com', mode, fixtures, fixture],
                         'package public C: pass\n', args.timeout, controlled=controlled)
