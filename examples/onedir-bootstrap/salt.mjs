// SPDX-License-Identifier: MIT
import { lstatSync, mkdirSync, readFileSync } from 'node:fs';
import process from 'node:process';
import { readlinkSync } from 'qaplet:fs';

// Original release assets, in upgrade order. Upper bounds on archive contents
// and path/link safety are enforced by qaplet:archive.
const manifest = [
  {
    version: '3006.23', python: 'python3.10',
    'win32-x64': '78bb2ab00c736688a6fe5b18868e3724dfd0b3507d2f1e2de18963c21abb86b3',
    'linux-x64': '339348fb6044a425b49317df854199df1d7fd43481e784113671d47e3c09d2aa',
    'linux-arm64': 'ccb91ece96bba5973ba16359b947d21553e21c81c97d0aeeb8b4a50b54df5310'
  },
  {
    version: '3008.6', python: 'python3.14',
    'win32-x64': 'b740326f555cece58348220d052ceb03fea2f600a6ac4055fb66564b3d9a1915',
    'linux-x64': '358fafbd598eee4854848068bd56dc718a1a955f8d6f56b983831bcaa3b82eda',
    'linux-arm64': '67c5629567b63a27c57be9f4086fbf123a77425b89e3e9ac966c231954ef4888'
  }
];

const host = process.platform + '-' + process.arch;
const linux = process.platform === 'linux';

function directory(path) {
  if (!lstatSync(path).isDirectory()) throw new Error('Expected directory ' + path);
  return path;
}

function file(path, launcher = false) {
  const info = lstatSync(path);
  if (!info.isFile() || !info.size || (launcher && linux && !(info.mode & 0o100))) {
    throw new Error('Invalid Salt file ' + path);
  }
  return info;
}

export const salt = {
  id: 'salt-onedir/' + host,
  releases: manifest.map(item => ({
    version: item.version, python: item.python, sha256: item[host], allowSymlinks: linux
  })),
  initialize(root) {
    // No daemon registration, execution or configuration migration.
    mkdirSync(root + '/config', 0o700);
  },
  onEntry({ name }) {
    if (name !== 'salt' && !name.startsWith('salt/')) throw new Error('Unexpected Salt layout');
  },
  path(payload) {
    return payload + '/salt';
  },
  health(path, { version, python }) {
    directory(path);
    const suffix = linux ? '' : '.exe';
    file(path + '/salt-call' + suffix, true);
    file(path + '/salt-minion' + suffix, true);
    let lib;
    if (linux) {
      const bin = directory(path + '/bin');
      file(bin + '/' + python, true);
      if (readlinkSync(bin + '/python3') !== python) throw new Error('Wrong Python link');
      lib = directory(directory(path + '/lib') + '/' + python);
    } else {
      file(directory(path + '/Scripts') + '/python.exe', true);
      lib = directory(path + '/Lib');
    }
    const pkg = directory(directory(lib + '/site-packages') + '/salt');
    file(pkg + '/scripts.py');
    const marker = pkg + '/_version.txt';
    if (file(marker).size !== version.length || readFileSync(marker, 'utf8') !== version) {
      throw new Error('Wrong Salt version');
    }
  }
};
