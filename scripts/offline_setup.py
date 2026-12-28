#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ubuntu producer for one offline installation set, using local public archives."""
import argparse
import io
from pathlib import Path
import tarfile
import tempfile

import m7_assets


def build(cli, output, platform, salt, python):
    linux = platform.startswith('linux-')
    if linux != bool(python):
        raise ValueError('Supply --python only for Linux targets')
    suffix = {'win32-x64': 'windows-amd64.zip', 'linux-x64': 'linux-x86_64.tar.xz',
              'linux-arm64': 'linux-arm64.tar.xz'}[platform]
    with tempfile.TemporaryDirectory() as tmp:
        files = {}
        for version in ('3006.23', '3008.6'):
            member = f'salt-{version}'
            files[member] = salt / member / f'{member}-onedir-{suffix}'
            overlay = Path(tmp) / (version + '.tar')
            with tarfile.open(overlay, 'w', format=tarfile.USTAR_FORMAT) as archive:
                item = tarfile.TarInfo('defaults.txt')
                data = f'release={version}\n'.encode('ascii')
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
            files['overlay-' + version] = overlay
        if linux:
            files['python'] = python
        return m7_assets.build(cli, output, 'setup', files, True, m7_assets.APP / 'offline.mjs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cli', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--platform', required=True, choices=('linux-x64', 'linux-arm64', 'win32-x64'))
    parser.add_argument('--salt', required=True, type=Path, help='Cache directory containing salt-VERSION/')
    parser.add_argument('--python', type=Path, help='CPython 3.8.20 install_only tar.gz for this Linux target')
    args = parser.parse_args()
    print(build(args.cli, args.output, args.platform, args.salt, args.python))
