#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public package fixtures with locked Node and bounded regular-file capture."""
import argparse
import os
from pathlib import Path
import platform
import shutil
import tarfile
import zipfile

from foundation import host_facts
from node_buffer_acceptance import NODE_ENVIRONMENT_VARIABLES, node_environment
from node_oracle import LOCK, configured_oracle, load, supervised
from workflow_support import identity, write_json

ROOT = Path(__file__).resolve().parents[1]
CASES = ('entry.cjs', 'conditions.cjs', 'conditions.mjs', 'targets.cjs', 'targets.mjs',
         'search.cjs', 'search.mjs', 'legacy.cjs', 'legacy.mjs', 'create-require.mjs')


def package_arguments(parser):
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--oracle-cache', type=Path,
                        help='Local locked Node archives, defaulting to the cache of executables/TARGET/node')
    parser.add_argument('--loader', type=Path)
    parser.add_argument('--output-dir', type=Path, required=True)


def package_oracle(args, output, report):
    evidence = report['oracle_configuration'] = {}
    report['oracle_lock'] = identity(LOCK)
    try:
        lock = load(LOCK)
        host = host_facts()
        system = {'Linux': 'linux', 'Darwin': 'darwin', 'Windows': 'win'}[host['os']]
        arch = {'x86_64': 'x64', 'aarch64': 'arm64'}[host['execution_arch']]
        target = system + '-' + arch
        executable = args.oracle.resolve()
        cache = args.oracle_cache if args.oracle_cache else executable.parents[2]
        evidence.update(target=target, profile=lock['profile'], flags=lock['flags'])
        oracle = configured_oracle(cache.resolve(), target, lock, output / 'oracle-profile',
                                   node_environment(), evidence, executable_override=executable)
    except (OSError, ValueError, KeyError, IndexError, tarfile.TarError, zipfile.BadZipFile) as error:
        evidence.update(status='not_run', error=str(error))
        report['status'] = 'not_run'
        write_json(output / 'report.json', report)
        print('not_run: ' + str(error))
        return None
    evidence['status'] = 'pass'
    report.update(oracle=evidence['executable'], flags=lock['flags'])
    return [oracle, *lock['flags']]


def run(argv, output, name, environment=None, *, cwd=None, stdin_bytes=b''):
    argv = [str(arg.absolute()) if isinstance(arg, Path) else str(arg) for arg in argv]
    executable = Path(argv[0])
    if executable.is_file():
        argv[0] = str(executable.resolve())
    elif found := shutil.which(argv[0]):
        argv[0] = str(Path(found).resolve())
    env = dict(os.environ if environment is None else environment)
    sentinels = {key: 'QAPLET_PACKAGE_ENVIRONMENT_SENTINEL' for key in NODE_ENVIRONMENT_VARIABLES}
    env.update(sentinels)
    directory = output.resolve() / name
    if cwd is None:
        cwd = directory
        cwd.mkdir()
    record = supervised(argv, directory, 30, node_environment(env), 8 * 1024 * 1024,
                        'regular-files', cwd=cwd.resolve(), stdin_bytes=stdin_bytes)
    record.update(reaped=record['exit_code'] is not None, environment_sentinels=sentinels,
                  cleared_environment_variables=list(NODE_ENVIRONMENT_VARIABLES), **record['logs'])
    return record


def completed(command):
    return command['exit_code'] == 0 and command['supervisor_reason'] is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    package_arguments(parser)
    parser.add_argument('--fixture-root', type=Path, default=ROOT / 'tests/fixtures/node-package')
    parser.add_argument('--case', action='append')
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(scope='13 ordinary public package resolution; unchanged assertion-only fixtures',
                  runner=identity(__file__), host=platform.platform(), artifact=identity(args.artifact),
                  inputs=[identity(path) for path in sorted(args.fixture_root.rglob('*')) if path.is_file()], cases=[])
    oracle = package_oracle(args, output, report)
    if oracle is None:
        return 1
    report['oracle_flags'] = report['flags']
    product = [*([args.loader] if args.loader else []), args.artifact, 'run', '--compat=node']
    warnings = {'legacy.cjs': (b'DEP0128', 1), 'legacy.mjs': (b'DEP0151', 2)}
    for name in args.case or CASES:
        fixture = (args.fixture_root / name).resolve()
        qaplet = run([*product, fixture], output, name + '-product')
        reference = run([*oracle, fixture], output, name + '-oracle')
        warning, count = warnings.get(name, (None, 0))

        def passed(command):
            if not completed(command) or command['stdout']['size_bytes']:
                return False
            stderr = Path(command['stderr']['path']).read_bytes()
            return stderr.count(warning) == count if warning else not stderr

        report['cases'].append(dict(id='13-' + name, fixture=identity(fixture), product=qaplet, oracle=reference,
                                    status='pass' if passed(qaplet) and passed(reference) else 'fail',
                                    expected_warning=warning.decode() if warning else None))
    report['status'] = 'pass' if all(row['status'] == 'pass' for row in report['cases']) else 'fail'
    write_json(output / 'report.json', report)
    print(report['status'])
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
