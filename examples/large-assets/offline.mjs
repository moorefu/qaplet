// SPDX-License-Identifier: MIT
// The imported index is part of the trusted application, never supplied by
// the archive. Use one journal selection for Salt, Python and the overlay.
import {lstatSync, readFileSync, writeFileSync} from 'node:fs';
import process from 'node:process';
import {configureLimits} from 'qaplet:archive';
import {openResource, readlinkSync} from 'qaplet:fs';
import {run} from './transaction.mjs';
import {salt} from './salt.mjs';
import index from './index.mjs';

const linux = process.platform === 'linux';
const python = {
  x64: ['ee45d21a2e2d51126e817ee8b070365c58e130382f49d7fa8573d31fcc9c120f', 5130, 79871589],
  arm64: ['791ebe9d406a3e4d9f61f2adeb8cb3b88775c29ae378a77741c8ee20c3db9fb4', 5114, 74527581]
}[process.arch];

function check(ok, reason) {
  if (!ok) throw Error(reason);
}
function directory(path) {
  check(lstatSync(path).isDirectory(), 'Expected directory ' + path);
  return path;
}

const profile = {
  ...salt,
  id: 'offline-v1/' + salt.id,
  initialize(root) {
    salt.initialize(root);
    writeFileSync(root + '/config/local.txt', 'theme=light\n', {flag:'wx', mode:0o600});
  },
  path(payload) { return payload.slice(0, -'/payload'.length); },
  health(slot, release) {
    salt.health(slot + '/payload/salt', release);
    const file = directory(slot + '/overlay') + '/defaults.txt';
    const expected = 'release=' + release.version + '\n';
    const stat = lstatSync(file);
    check(stat.isFile() && stat.size === expected.length &&
          readFileSync(file, 'utf8') === expected, 'Wrong overlay');
    if (linux) {
      const base = directory(directory(slot + '/runtime') + '/python');
      const bin = directory(base + '/bin');
      const exe = lstatSync(bin + '/python3.8');
      check(exe.isFile() && exe.size && (exe.mode & 0o100) &&
            readlinkSync(bin + '/python3') === 'python3.8', 'Wrong Python');
    }
  }
};

async function setup(args) {
  const [action, root] = args;
  check(args.length === 2 && ['install','upgrade','rollback','health','status','recover'].includes(action),
        'Expected (install|upgrade|rollback|health|status|recover) ROOT');
  if (action !== 'install' && action !== 'upgrade') return run(profile, {root, action});

  // Constrain this application to its approved releases. The larger profile
  // is optional for other applications, never selected by an archive header.
  configureLimits({maxInputBytes:64 << 20, maxEntries:12000});
  const release = profile.releases[action === 'install' ? 0 : 1];
  const opened = [];
  async function open(name) {
    const reader = await openResource(index, name);
    opened.push(reader);
    return reader;
  }
  const layers = [];
  let report;
  try {
    const archive = await open('salt-' + release.version);
    const reader = await open('overlay-' + release.version);
    layers.push({
      name:'overlay', reader, options:{sha256:reader.info.sha256, maxEntries:1, maxFileBytes:64},
      check(info) { check(info.files === 1 && info.entries === 1, 'Wrong overlay inventory'); }
    });
    if (linux) {
      const [sha256, entries, bytes] = python;
      layers.push({
        name:'runtime', reader:await open('python'),
        options:{sha256, policy:'target', allowSymlinks:true, maxEntries:entries},
        check(info) {
          check(info.caseSensitive && info.links === 1048 && info.entries === entries &&
                info.bytes === bytes, 'Wrong Python inventory');
        }
      });
    }
    report = run(profile, {root, action, archive, version:release.version, layers});
  } finally {
    await Promise.all(opened.map(reader => reader.close()));
  }
  report.resources = opened.map(reader => ({name:reader.info.name, ...reader.resourceUsage()}));
  return report;
}

try { console.log(JSON.stringify(await setup(process.argv.slice(2)))); }
catch (error) {
  console.error(JSON.stringify({reason:error.message, code:error.code, entry:error.entry}));
  process.exitCode = 1;
}
