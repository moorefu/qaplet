from hashlib import sha256
from io import BytesIO
import json
import lzma
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
from urllib.error import URLError
from urllib.request import urlopen


root = Path('/mnt/d/Workspace/dairn/qaplet')
lock = json.loads((root / 'guests/arm64.lock.json').read_bytes())
cache = root / '.cache/guests'
inputs = cache / 'inputs'
stage = cache / 'm3-python-arm64-20261031'
report = root / 'out/qaplet-m3/reviews/continuation-20261129/45-arm64-python-v2.json'
publisher = '/usr/share/keyrings/ubuntu-archive-keyring.gpg'


def identity(path):
    payload = path.read_bytes()
    return {'path': str(path), 'sha256': sha256(payload).hexdigest(), 'size_bytes': len(payload)}


def fields(raw):
    return dict(line.split(': ', 1) for line in raw.splitlines() if line and not line[0].isspace() and ': ' in line)


def select_index(pocket):
    release = inputs / (pocket + '-InRelease')
    index = inputs / (pocket + '-main-arm64-Packages.xz')
    selected = {name: identity(path) for name, path in (('release', release), ('index', index))}
    if pocket == 'noble-updates':
        for value in selected.values():
            expected = lock['metadata'][Path(value['path']).name]
            assert all(value[key] == expected[key] for key in ('sha256', 'size_bytes'))
    signature = subprocess.run(['gpgv', '--status-fd', '1', '--keyring', publisher, str(release)],
                               check=True, capture_output=True, text=True, timeout=20)
    assert f'[GNUPG:] VALIDSIG {lock["signer_fingerprint"]} ' in signature.stdout
    index_ref = [selected['index']['sha256'], str(selected['index']['size_bytes']), 'main/binary-arm64/Packages.xz']
    assert any(line.split() == index_ref for line in release.read_text(encoding='utf-8').splitlines())
    selected.update(signature=signature.stdout, diagnostic=signature.stderr)
    records = [fields(value) for value in lzma.decompress(index.read_bytes()).decode().split('\n\n')]
    return selected, {row['Package']: row for row in records if row.get('Architecture') == 'arm64'}


def download(row):
    path = row['Filename']
    assert path.startswith('pool/main/') and '..' not in PurePosixPath(path).parts
    local = stage / PurePosixPath(path).name
    expected = dict(sha256=row['SHA256'], size_bytes=int(row['Size']))
    if not local.exists():
        for base in (lock['archive_base_url'], lock['original_archive_base_url']):
            try:
                with urlopen(base + path, timeout=20) as response:
                    payload = response.read(expected['size_bytes'] + 1)
                if len(payload) == expected['size_bytes'] and sha256(payload).hexdigest() == expected['sha256']:
                    with local.open('xb') as destination:
                        destination.write(payload)
                    break
            except (OSError, TimeoutError, URLError):
                continue
    observed = identity(local)
    assert all(observed[key] == value for key, value in expected.items())
    return observed


def selected_member(name, member):
    path = member.name.removeprefix('./')
    if name == 'python3.12-minimal':
        return ('bin/python3.12',) if path == 'usr/bin/python3.12' else ()
    if name.startswith('libpython'):
        if member.isfile() and path.startswith('usr/lib/python3.12/') and not path.endswith(('.pyc', '/')):
            return (path.removeprefix('usr/'),)
        return ()
    libraries = {'libexpat1': ('libexpat.so.1',), 'zlib1g': ('libz.so.1',), 'libffi8': ('libffi.so.8',),
                 'libssl3t64': ('libssl.so.3', 'libcrypto.so.3')}
    return tuple('lib/aarch64-linux-gnu/' + lib for lib in libraries[name] if path.endswith('/' + lib))


stage.mkdir(exist_ok=True)
assert not report.exists()
updates_provenance, updates = select_index('noble-updates')
base_provenance, base = select_index('noble')
result = {'status': 'fail', 'snapshot': lock['snapshot_id'], 'source': identity(Path(__file__)),
          'metadata': [updates_provenance, base_provenance], 'packages': [], 'members': []}
artifact = stage / 'python-runtime-v2.tar.gz'
try:
    require = ['python3.12-minimal', 'libpython3.12-minimal', 'libpython3.12-stdlib', 'libexpat1', 'zlib1g', 'libffi8', 'libssl3t64']
    assert not artifact.exists()
    paths = set()
    with tarfile.open(artifact, 'w:gz', compresslevel=4) as output:
        for name in require:
            row = updates[name] if name in updates else base[name]
            package = download(row)
            result['packages'].append({'name': name, 'version': row['Version'], 'filename': row['Filename'], **package})
            archive = subprocess.check_output(['dpkg-deb', '--fsys-tarfile', package['path']], timeout=45)
            with tarfile.open(fileobj=BytesIO(archive)) as source:
                for member in source:
                    for target in selected_member(name, member):
                        if member.isdir() or target in paths:
                            continue
                        stream = source.extractfile(member)
                        if stream is None:
                            continue
                        data = stream.read()
                        new = tarfile.TarInfo(target)
                        new.size, new.mode = len(data), 0o755 if target.startswith('bin/') else 0o644
                        output.addfile(new, BytesIO(data))
                        result['members'].append({'package': name, 'source': member.name, 'target': target,
                                                  'sha256': sha256(data).hexdigest(), 'size_bytes': len(data)})
                        paths.add(target)
    assert 'bin/python3.12' in paths and 'lib/python3.12/encodings/__init__.py' in paths
    result.update(status='pass', bundle=identity(artifact))
except (OSError, ValueError, KeyError, AssertionError, subprocess.SubprocessError) as error:
    result['reason'] = str(error) or type(error).__name__
finally:
    report.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(result['status'], len(result['members']))
raise SystemExit(result['status'] != 'pass')
