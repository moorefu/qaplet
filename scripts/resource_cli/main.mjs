// SPDX-License-Identifier: MIT
// Installed only in the portable Installer builder. The worker delegates all
// ordinary QJB work to this very CLI without a shell, downloads or a compiler.
import {execFile} from 'node:child_process';
import {Buffer} from 'node:buffer';
import {closeSync, lstatSync, openSync, realpathSync, rmSync, unlinkSync} from 'node:fs';
import {basename, dirname, isAbsolute, join, relative, sep} from 'node:path';
import process from 'node:process';
import {chmodSync, cpSync, mkdtempSync} from 'qaplet:fs';
import {copy, hostLayout, plan, read, requireValue, scan, validate, write} from './store.mjs';

function invoke(...args) {
  return new Promise((resolve, reject) => {
    execFile(process.execPath, args, {encoding: 'utf8', maxBuffer: 4 * 1024 ** 2}, (error, stdout, stderr) => {
      if (error) reject(new Error(stderr || error.message));
      else resolve(stdout);
    });
  });
}

function withFile(path, use) {
  const stat = lstatSync(path);
  requireValue(stat.isFile() && Number.isSafeInteger(stat.size), 'Expected a stable local file');
  const fd = openSync(path, 'r');
  try { return use(fd, stat.size); }
  finally { closeSync(fd); }
}

// All outputs must be new. Remove only files created by this invocation.
// A private, stable, trusted source and output directory is required.
function output(path, create, executable = false) {
  const fd = openSync(path, 'wx', 0o600);
  try {
    try { create(fd); }
    finally { closeSync(fd); }
    if (executable) chmodSync(path, 0o755);
  } catch (error) {
    unlinkSync(path);
    throw error;
  }
}

function emit(path, layout, asset, host) {
  const {lead, prefix, directory, trailer, index} = layout;
  const [record] = index.entries;
  output(path, fd => {
    if (host) withFile(host, src => copy(src, fd, prefix));
    write(fd, lead);
    withFile(asset, (src, size) => {
      requireValue(size === record.size, 'Asset size changed');
      copy(src, fd, size, record.sha256);
    });
    write(fd, directory);
    write(fd, trailer);
  }, !!host);
}

function render(index) {
  return Buffer.from('export default ' + JSON.stringify(index) + ';\n');
}

function buildSidecar(input, dest) {
  requireValue(basename(dest) === 'assets.qap', 'Expected output name assets.qap');
  const layout = plan(withFile(input, (fd, length) => scan(fd, 0, length)));
  emit(dest, layout, input);
  return layout.index;
}

async function build(command, source, asset, destination) {
  const compile = command === 'compile';
  requireValue(lstatSync(source).isDirectory(), 'Expected an application directory');
  requireValue(compile || destination.endsWith('.qjb'), 'Expected .qjb output');
  // Stage only application code. Otherwise the ordinary packer also embeds
  // a second copy of the STORE input and can hit the legacy QJB size limit.
  const local = relative(realpathSync(source), realpathSync(asset));
  requireValue(isAbsolute(local) || local.startsWith('..' + sep),
    'Keep the STORE input outside the application directory');
  const record = withFile(asset, (fd, length) => scan(fd, 0, length));
  const scratch = mkdtempSync(destination + '.work-');
  try {
    const app = join(scratch, 'source');
    cpSync(source, app, {recursive: true});
    const generated = join(app, 'asset-index.mjs');
    async function stage(stem, index) {
      const qjb = join(scratch, stem + '.qjb');
      output(generated, fd => write(fd, render(index)));
      await invoke('pack', app, '-o', qjb);
      await invoke('verify', qjb, '--portable');
      if (!compile) return qjb;
      const host = join(scratch, stem + '.com');
      await invoke('compile', qjb, '-o', host);
      return host;
    }
    if (!compile) {
      const layout = plan(record);
      const qjb = await stage('app', layout.index);
      const sidecar = join(dirname(destination), 'assets.qap');
      emit(sidecar, layout, asset);
      try {
        output(destination, fd => withFile(qjb, (src, size) => copy(src, fd, size)));
      } catch (error) {
        unlinkSync(sidecar);
        throw error;
      }
      return layout.index;
    }
    // Fixed-width offsets and hashes keep the two QJB layouts identical.
    const probe = await stage('layout', plan(record, {prefix: 0, directory: Buffer.alloc(0), count: 0}).index);
    const expected = plan(record, withFile(probe, hostLayout));
    unlinkSync(generated);
    const host = await stage('host', expected.index);
    const actual = plan(record, withFile(host, hostLayout));
    requireValue(render(actual.index).equals(render(expected.index)), 'Unstable APE layout');
    emit(destination, actual, asset, host);
    return actual.index;
  } finally {
    rmSync(scratch, {recursive: true, force: true});
  }
}

async function inspect(input, verify) {
  const packaged = input.endsWith('.qjb');
  const sidecar = packaged ? join(dirname(input), 'assets.qap') : input;
  requireValue(basename(sidecar) === 'assets.qap', 'Expected assets.qap or a .qjb');
  const index = withFile(sidecar, (fd, size) => validate(fd, size, verify));
  if (packaged) {
    // Never import the application's JavaScript when inspecting a package.
    const app = JSON.parse(await invoke('inspect', input, '--json'));
    const entry = app.members.find(member => member.path === 'app/asset-index.mjs');
    requireValue(entry && entry.size <= 4 * 1024 ** 2, 'Missing or oversized asset index');
    const data = withFile(input, fd => read(fd, entry.dataOffset, entry.size));
    if (verify) requireValue(render(index).equals(data), 'Asset digest or index mismatch');
    else {
      const raw = data.toString('utf8');
      requireValue(raw.startsWith('export default ') && raw.endsWith(';\n'), 'Invalid asset index');
      const claimed = JSON.parse(raw.slice(15, -2));
      requireValue(Array.isArray(claimed?.entries) && claimed.entries.length === 1 &&
        claimed.entries[0], 'Invalid STORE entry');
      const {size, crc} = index.entries[0];
      const {hashes, sha256} = claimed.entries[0];
      const expected = plan({size, crc, hashes, sha256}).index;
      requireValue(render(expected).equals(data), 'Inconsistent STORE index');
    }
  }
  return index;
}

async function main() {
  const [cmd, input, option, ...args] = process.argv.slice(2);
  const standalone = option === '--assets';
  let index;
  if (cmd === 'inspect' || cmd === 'verify') {
    requireValue(standalone && (!args.length || (args.length === 1 &&
      args[0] === (cmd === 'inspect' ? '--json' : '--portable'))), 'Expected --assets');
    index = await inspect(input, cmd === 'verify');
  } else if (standalone) {
    requireValue(cmd === 'pack' && args.length === 2 && args[0] === '-o', 'Expected -o assets.qap');
    index = buildSidecar(input, args[1]);
  } else {
    requireValue(option === '--store' && args.length === 3 && args[1] === '-o', 'Expected --store file -o output');
    index = await build(cmd, input, args[0], args[2]);
  }
  const [record] = index.entries;
  console.log(JSON.stringify({command: cmd, name: record.name, size: record.size,
    offset: record.offset, store: index.external ? 'assets.qap' : 'APE', zip64: index.external,
    compression: 'STORE', readAt: true, stream: true, block: 262144,
    integrity: cmd === 'inspect' ? 'framing-only' : cmd !== 'verify' ? 'written'
      : input.endsWith('.qjb') ? 'matches-unsigned-qjb' : 'crc-only',
    sha256: record.sha256}));
}

try { await main(); }
catch (error) {
  console.error('qaplet: ' + error.message);
  process.exitCode = 1;
}
