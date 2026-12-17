# SPDX-License-Identifier: MIT
"""Replay private QJB content checks against a supplied Linux APE image."""
import binascii
import hashlib
import io
import json
from pathlib import Path

import foundation
from qjb_manifest import BUILD_INFO, canonical, commitment, default_manifest, resource_index
from qjb_zip import APP, BUILD, MAX_MANIFEST, METADATA, RESOURCES, Member, write_directory


EXIT_CODES = {'success': 0, 'content': 1, 'open': 2, 'index': 3}


def _resources(files):
    return resource_index({name: commitment(data) for name, data in files.items() if name != RESOURCES})


def _sealed(files):
    return {**files, RESOURCES: canonical(_resources(files))}


def _package(entry, kind=None, extra=None):
    app = default_manifest('main.mjs')
    app['entry'] = entry
    app['moduleType'] = kind or ('commonjs' if entry.endswith('.cjs') else 'module')
    return _sealed({APP: canonical(app), BUILD: canonical(BUILD_INFO), entry: b'// entry\n', **(extra or {})})


def _archive(files, bad_crc=None, overrun=None):
    """Recompute both copies of every CRC, independent of resources.json."""
    stream = io.BytesIO()
    members = []
    for name, data in sorted(files.items()):
        crc = binascii.crc32(data) ^ int(name == bad_crc)
        size = len(data) + int(name == overrun)
        member = Member(name, size, crc, stream.tell())
        members.append(member)
        stream.write(member.local())
        stream.write(data)
    write_directory(stream, members)
    return stream.getvalue()


def run_cases(launch, directory):
    """Return ordered rows for [absolute loader, absolute image].

    The missing-file control is recorded separately in open-control.json.
    The fresh directory retains packages, raw logs and cases.jsonl through
    the first failure, even when the caller cannot receive a return value.
    """
    if len(launch) != 2 or not all(Path(arg).is_absolute() for arg in launch):
        raise ValueError('expected absolute loader and image paths')
    directory = directory.resolve(strict=True)
    if not directory.is_dir() or any(directory.iterdir()):
        raise ValueError('expected an empty case directory')
    records = []

    def capture(label, stage, path, **sample):
        record, _, _ = foundation.command([*launch, path], directory, label, timeout=30)
        return dict(case=label, **sample, expected_stage=stage, expected_returncode=EXIT_CODES[stage],
                    returncode=record['exit_code'], command=record)

    def require_result(row, expected_stdout):
        record = row['command']
        stdout = Path(record['stdout_log']).read_bytes()
        stderr = Path(record['stderr_log']).read_bytes()
        expected = (row['expected_returncode'], expected_stdout)
        if record['timed_out'] or (record['exit_code'], stdout) != expected or stderr:
            raise RuntimeError(f"{row['case']}: expected {row['expected_stage']} {expected!r}, "
                               f"got {record['exit_code']}, timeout={record['timed_out']}, "
                               f"stdout={stdout[:600]!r}, stderr={stderr[:600]!r}, logs in {directory}")

    absent = directory / 'absent.qjb'
    control = capture('open-control', 'open', absent)
    (directory / 'open-control.json').write_text(json.dumps(control) + '\n', encoding='utf-8')
    require_result(control, b'')
    if absent.exists() or absent.is_symlink():
        raise RuntimeError(f'expected a missing file for open-control: {absent}')

    def check(label, stage, data, entry=None):
        path = directory / (label + '.qjb')
        with path.open('xb') as stream:
            stream.write(data)
        row = capture(label, stage, path, entry=entry, size=len(data), sha256=hashlib.sha256(data).hexdigest())
        with (directory / 'cases.jsonl').open('a', encoding='utf-8') as log:
            log.write(json.dumps(row, separators=(',', ':')) + '\n')
        require_result(row, entry.encode('ascii') + b'\n' if entry is not None else b'')
        records.append(row)

    main = 'app/main.mjs'
    files = _package(main, extra={'app/empty': b''})
    check('stale-sha256', 'content', _archive({**files, main: b'// other\n'}))
    check('default', 'success', _archive(files), main)
    for label, entry, kind in (
        ('commonjs', 'app/lib/a b.cjs', 'commonjs'),
        ('js-module', 'app/app/main.js', 'module'),
        ('js-commonjs', 'app/lib/[a]+&=,~.js', 'commonjs'),
        ('max-path', 'app/' + 'a' * 250 + '/' + 'z' * 253 + '.mjs', 'module'),
    ):
        check(label, 'success', _archive(_package(entry, kind)), entry)

    # Both entry names exist and have the same length. Only the app digest changes.
    alternate = _package('app/x.js', extra={'app/y.js': b''})
    changed = {**alternate, APP: alternate[APP].replace(b'app/x.js', b'app/y.js')}
    check('stale-app-digest', 'content', _archive(changed))
    check('changed-entry', 'success', _archive(_sealed(changed)), 'app/y.js')
    large = bytes(range(256)) * 1025 + b'!'
    mixed = _package(main, extra={
        'app/assets/data': large, 'app/LICENSE.json': b'{}', 'app/licence.txt': b'license',
        'app/docs/NoTiCe.more.txt': b'notice', 'app/COPYING': b'', 'app/License': b'license',
        'app/LICENSE.js': b'', 'app/sub/package.json': b'{}', 'app/other.JS': b'asset',
        'app/NOTICES': b'asset',
    })
    check('purposes-multiblock', 'success', _archive(mixed), main)
    check('late-change', 'content', _archive({**mixed, 'app/assets/data': large[:-1] + b'?'}))
    many = _package(main, extra={f'app/data/{i:04}': b'' for i in range(500)})
    check('multiblock-resources', 'success', _archive(many), main)
    check('empty-entry', 'success', _archive(_sealed({**files, main: b''})), main)

    for name in (*METADATA, main, 'app/empty'):
        check('crc-' + name.split('/')[-1], 'content', _archive(files, bad_crc=name))
    for name in (*METADATA, main):
        missing = {key: data for key, data in files.items() if key != name}
        stage = 'index' if name in METADATA else 'content'
        data = _archive(missing if name == RESOURCES else _sealed(missing))
        check('missing-' + name.split('/')[-1], stage, data)
    check('overrun', 'index', _archive(files, overrun=main))
    check('truncated', 'index', _archive(files)[:-1])
    check('manifest-limit', 'index', _archive(_sealed({**files, APP: b'x' * (MAX_MANIFEST + 1)})))
    check('non-ascii-path', 'index', _archive(_package('app/字.mjs')))
    check('long-path', 'index', _archive(_package('app/' + 'x' * 505 + '.mjs')))
    check('asset-alias', 'index', _archive(_package(main, extra={'app/Assets/a': b''})))

    # Regenerate the resource commitments even for malformed JSON. Rejection
    # must depend on the app/build contract, not on a stale digest or CRC.
    app = files[APP]
    for label, raw in (
        ('duplicate-entry', b'{"entry":"app/missing.js",' + app[1:]),
        ('unknown-key', b'{"a":0,' + app[1:]),
        ('duplicate-nested', app.replace(b'"capabilities":[]', b'"capabilities":[],"capabilities":[]')),
        ('integer-type', app.replace(b'Version":1', b'Version":true')),
        ('wrong-engine', app.replace(b'quickjs', b'other')),
        ('wrong-root', app.replace(b'app/assets', b'app/Assets')),
        ('wrong-encoding', b'\xef\xbb\xbf' + app),
        ('escaped-entry', app.replace(b'main', b'\\u006dain')),
        ('entry-nul', app.replace(b'main.mjs', b'main.mjs\x00.cjs')),
        ('entry-too-long', app.replace(b'main.mjs', b'x' * 505 + b'.mjs')),
        ('entry-case', app.replace(b'main.mjs', b'Main.mjs')),
        ('missing-lf', app[:-1]),
        ('extra-bytes', app + b'\0'),
        ('capabilities', app.replace(b'"capabilities":[]', b'"capabilities":["fs"]')),
        ('platforms', app.replace(b'"platforms":[]', b'"platforms":["linux"]')),
        ('complex-name', app.replace(b'"name":"app"', br'"name":"a\"b"')),
        ('other-version', app.replace(b'0.0.0', b'1.0.0')),
    ):
        if raw == app:
            raise ValueError(f'{label}: unchanged manifest')
        check(label, 'content', _archive(_sealed({**files, APP: raw})))
    for label, entry, kind in (
        ('mjs-commonjs', main, 'commonjs'), ('cjs-module', 'app/x.cjs', 'module'),
        ('bad-kind', 'app/a.js', 'script'), ('json-entry', 'app/x.json', 'module'),
        ('uppercase-extension', 'app/x.JS', 'module'),
    ):
        check(label, 'content', _archive(_package(entry, kind)))
    build = files[BUILD]
    for label, raw in (
        ('duplicate-build', b'{"compiler":null,' + build[1:]),
        ('wrong-build', build.replace(b'1980', b'2026')),
        ('build-no-lf', build[:-1]),
    ):
        check(label, 'content', _archive(_sealed({**files, BUILD: raw})))

    def changed_index(label, rows):
        resources = {**_resources(files), 'members': rows}
        check(label, 'content', _archive({**files, RESOURCES: canonical(resources)}))

    rows = _resources(files)['members']
    changed_index('order', rows[::-1])
    changed_index('omitted-row', rows[:-1])
    changed_index('duplicate-row', [*rows, rows[-1]])
    for field, value in (('path', 'app/Main.mjs'), ('size', 8), ('purpose', 'source'),
                         ('compression', 'store'), ('sha256', rows[-1]['sha256'].upper())):
        changed_index('row-' + field, [*rows[:-1], {**rows[-1], field: value}])
    check('resources-lf', 'content', _archive({**files, RESOURCES: files[RESOURCES][:-1]}))
    check('resources-nul', 'content', _archive({**files, RESOURCES: files[RESOURCES] + b'\0'}))
    return records
