# SPDX-License-Identifier: MIT
"""QJB v1 application manifest and canonical content commitments."""
import hashlib
import json
import re

from qjb_zip import METADATA, RESOURCES, QjbError, require, validate_path


BUILD_INFO = {
    'schema': 'qaplet.build-info.v1',
    'tool': 'qjb.py',
    'compiler': None,
    'nodeOracle': None,
    'timestamp': '1980-01-01T00:00:00Z',
}


def canonical(value):
    try:
        return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                           allow_nan=False) + '\n').encode('utf-8')
    except (ValueError, RecursionError) as exc:
        raise QjbError('ERR_QJB_MANIFEST: invalid JSON value') from exc


def default_manifest(entry):
    require(not entry.startswith('app/'), 'MANIFEST', '--entry must not include the app/ prefix')
    return {
        'schema': 'qaplet.app.v1', 'name': 'app', 'version': '0.0.0', 'entry': 'app/' + entry,
        'moduleType': 'commonjs' if entry.endswith('.cjs') else 'module',
        'engine': 'quickjs', 'nodeCompatibility': 'node24-subset',
        'requirements': {'capabilities': [], 'platforms': []},
        'assets': {'root': 'app/assets'},
        'integrity': {'manifestVersion': 1, 'digestAlgorithm': 'sha256'},
    }


def parse_manifest(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), 'MANIFEST', 'duplicate JSON key')
        return obj

    try:
        return json.loads(data.decode('utf-8'), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise QjbError('ERR_QJB_MANIFEST: invalid UTF-8 JSON or duplicate key') from exc


def validate_manifest(app, names):
    model = default_manifest('main.mjs')
    require(isinstance(app, dict) and app.keys() == model.keys(), 'MANIFEST', 'invalid app fields')
    for key in ('schema', 'engine', 'nodeCompatibility', 'assets', 'integrity'):
        require(app[key] == model[key], 'MANIFEST', f'unsupported {key}')
    require(type(app['integrity']['manifestVersion']) is int, 'MANIFEST', 'invalid integrity version')
    for key in ('name', 'version'):
        value = app[key]
        require(isinstance(value, str) and 0 < len(value) <= 256 and value.isprintable()
                and value == value.strip(), 'MANIFEST', f'invalid {key}')
    requirements = app['requirements']
    require(isinstance(requirements, dict) and requirements.keys() == model['requirements'].keys(),
            'MANIFEST', 'invalid requirements')
    for key, values in requirements.items():
        require(isinstance(values, list) and
                all(isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}', v)
                    for v in values) and len(values) == len(set(values)), 'MANIFEST', f'invalid {key}')
    root = app['assets']['root']
    for path in names:
        folded = path.casefold()
        require(folded != root and (not folded.startswith(root + '/') or path.startswith(root + '/')),
                'PATH', 'asset root must be a directory with its declared spelling')
    entry, kind = app['entry'], app['moduleType']
    require(isinstance(entry, str) and entry.startswith('app/') and entry in names,
            'MANIFEST', 'missing application entry')
    validate_path(entry)
    require(kind in ('module', 'commonjs') and
            (entry.endswith('.js') or (kind == 'module' and entry.endswith('.mjs')) or
             (kind == 'commonjs' and entry.endswith('.cjs'))), 'MANIFEST', 'invalid entry module type')


def purpose(path):
    if path in METADATA:
        return 'metadata'
    if path.endswith(('.mjs', '.cjs', '.js')):
        return 'module'
    if path.endswith('.json'):
        return 'json'
    if path.rsplit('/', 1)[1].split('.')[0].lower() in ('license', 'licence', 'copying', 'notice'):
        return 'license'
    return 'asset'


def resource_index(digests):
    rows = []
    for path, (size, sha256) in sorted(digests.items()):
        if path != RESOURCES:
            rows.append(dict(path=path, size=size, sha256=sha256, compression='STORE', purpose=purpose(path)))
    return {'schema': 'qaplet.resources.v1', 'members': rows}


def commitment(data):
    return len(data), hashlib.sha256(data).hexdigest()
