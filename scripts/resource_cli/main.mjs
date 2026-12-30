// SPDX-License-Identifier: MIT
// Installed only in the portable Installer builder. The worker delegates all
// ordinary QJB work to this very CLI without a shell, downloads or a compiler.
import {execFile} from 'node:child_process';
import {Buffer} from 'node:buffer';
import {closeSync, existsSync, lstatSync, openSync, realpathSync, rmSync, unlinkSync} from 'node:fs';
import {basename, dirname, isAbsolute, join, relative, sep} from 'node:path';
import process from 'node:process';
import {chmodSync, cpSync, mkdtempSync} from 'qaplet:fs';
import {copy, extract, hostLayout, plan, read, requireValue, scan, validate, validateEmbedded, write} from './store.mjs';

// WSL can dispatch an MZ child to Windows and lose its Linux cwd and pipes.
// Pass the absolute APE as a script, never a shell command string.
const interop = process.platform === 'linux' && existsSync('/proc/sys/fs/binfmt_misc/WSLInterop');
class UsageError extends Error {
  constructor() { super('INVALID_ARGUMENT'); }
}

function invoke(...args) {
  return new Promise((resolve, reject) => {
    const program = interop ? '/bin/sh' : process.execPath;
    if (interop) args.unshift(process.execPath);
    execFile(program, args, {encoding: 'utf8', maxBuffer: 1024 ** 2}, (error, stdout, stderr) => {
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

// Let the ordinary QJB reader validate the entire file. Its full JSON
// description can exceed child stdout limits. Only read the requested
// canonical STORE member from a stable application in the private workspace.
async function metadata(path, name, limit) {
  const report = await invoke('verify', path, '--portable');
  requireValue(report.startsWith("verified 'app/"), 'Missing QJB verification receipt');
  const wanted = Buffer.from(name);
  return withFile(path, (fd, length) => {
    let at = 0;
    for (let i = 0; i < 8192 && at + 30 <= length; i++) {
      const local = read(fd, at, 30);
      if (local.readUInt32LE(0) !== 0x04034b50) break;
      const size = local.readUInt32LE(18);
      const n = local.readUInt16LE(26);
      const start = at + 30 + n;
      requireValue(n && n <= 512 && local.readUInt16LE(8) === 0 && !local.readUInt16LE(28) &&
        size === local.readUInt32LE(22) && start + size <= length, 'Invalid QJB member');
      if (n === wanted.length && read(fd, at + 30, n).equals(wanted)) {
        requireValue(size <= limit, 'Oversized QJB metadata');
        return read(fd, start, size);
      }
      at = start + size;
    }
    throw new Error('Missing QJB metadata: ' + name);
  });
}

function scanInput(source, asset, embedded) {
  // Stage only application code. Otherwise the ordinary packer also embeds
  // a second copy of the STORE input and can hit the legacy QJB size limit.
  const local = relative(realpathSync(source), realpathSync(asset));
  requireValue(isAbsolute(local) || local.startsWith('..' + sep),
    'Keep the STORE input outside the application directory');
  return withFile(asset, (fd, length) => {
    requireValue(!embedded || length < 2 ** 31, 'Use external assets.qap');
    return scan(fd, 0, length);
  });
}

function publishPair(destination, layout, asset, publish) {
  const sidecar = join(dirname(destination), 'assets.qap');
  emit(sidecar, layout, asset);
  try { publish(); }
  catch (error) {
    unlinkSync(sidecar);
    throw error;
  }
}

async function build(command, source, asset, destination, entry, external, modeArgs) {
  const compile = command === 'compile';
  requireValue(lstatSync(source).isDirectory(), 'Expected an application directory');
  requireValue(compile || destination.endsWith('.qjb'), 'Expected .qjb output');
  const record = scanInput(source, asset, compile);
  const side = external === undefined ? undefined : plan(scanInput(source, external, false));
  if (side) requireValue(record.size + side.index.entries[0].size <= 8 * 1024 ** 3,
                         'Combined resource budget exceeded');
  const bind = index => side ? {...index, sidecar: side.index} : index;
  const scratch = mkdtempSync(destination + '.work-');
  try {
    const app = join(scratch, 'source');
    cpSync(source, app, {recursive: true});
    // Resolve the entry on the original file set. A generated module must
    // neither become the only candidate nor turn a sole start.mjs ambiguous.
    const original = join(scratch, 'original.qjb');
    const choice = entry === undefined ? [] : ['--entry', entry];
    await invoke('pack', app, ...choice, '-o', original);
    const manifest = await metadata(original, '.qaplet/app.json', 1024);
    const selected = JSON.parse(manifest.toString('utf8')).entry;
    requireValue(selected.startsWith('app/'), 'Expected an application entry');
    unlinkSync(original);
    const generated = join(app, 'asset-index.mjs');
    async function stage(stem, index) {
      const qjb = join(scratch, stem + '.qjb');
      output(generated, fd => write(fd, render(bind(index))));
      await invoke('pack', app, '--entry', selected.slice(4), '-o', qjb);
      await invoke('verify', qjb, '--portable');
      if (!compile) return qjb;
      const host = join(scratch, stem + '.com');
      await invoke('compile', qjb, ...modeArgs, '-o', host);
      return host;
    }
    if (!compile) {
      const layout = plan(record);
      const qjb = await stage('app', layout.index);
      publishPair(destination, layout, asset, () =>
        output(destination, fd => withFile(qjb, (src, size) => copy(src, fd, size))));
      return layout.index;
    }
    // Fixed-width offsets and hashes keep the two QJB layouts identical.
    const probe = await stage('layout', plan(record, {prefix: 0, directory: Buffer.alloc(0), count: 0}).index);
    const expected = plan(record, withFile(probe, hostLayout));
    unlinkSync(generated);
    const host = await stage('host', expected.index);
    const actual = plan(record, withFile(host, hostLayout));
    requireValue(render(actual.index).equals(render(expected.index)), 'Unstable APE layout');
    const publish = () => emit(destination, actual, asset, host);
    if (side) publishPair(destination, side, external, publish);
    else publish();
    return bind(actual.index);
  } finally {
    rmSync(scratch, {recursive: true, force: true});
  }
}

async function packageIndex(input) {
  const data = await metadata(input, 'app/asset-index.mjs', 4 * 1024 ** 2);
  const raw = data.toString('utf8');
  requireValue(raw.startsWith('export default ') && raw.endsWith(';\n'), 'Invalid asset index');
  const claimed = JSON.parse(raw.slice(15, -2));
  requireValue(Array.isArray(claimed?.entries) && claimed.entries.length === 1 &&
    claimed.entries[0], 'Invalid STORE entry');
  return {data, record: claimed.entries[0], sidecar: claimed.sidecar};
}

async function inspectApp(input, verify) {
  const scratch = mkdtempSync('.qaplet-inspect-');
  try {
    const qjb = join(scratch, 'app.qjb');
    const host = join(scratch, 'host.com');
    withFile(input, (fd, size) => output(qjb, dest => extract(fd, size, dest)));
    const {data, record, sidecar} = await packageIndex(qjb);
    // This only selects the reference template. validateEmbedded below
    // compares every byte of its host prefix, including the entire PE header.
    const gui = withFile(input, (fd, size) => {
      const pe = read(fd, 60, 4).readUInt32LE(0);
      requireValue(pe >= 64 && pe + 94 <= Math.min(size, 1 << 20), 'Invalid host PE offset');
      return read(fd, pe + 92, 2).readUInt16LE(0) === 2;
    });
    await invoke('compile', qjb, ...(gui ? ['--mode', 'gui'] : []), '-o', host);
    const index = withFile(input, (fd, size) => withFile(host, (template, length) =>
      validateEmbedded(fd, size, template, length, record, verify)));
    if (sidecar !== undefined) {
      requireValue(Array.isArray(sidecar?.entries) && sidecar.entries.length === 1 &&
        sidecar.entries[0], 'Invalid sidecar entry');
      index.sidecar = checkSidecar(join(dirname(input), 'assets.qap'), verify, sidecar.entries[0]);
      requireValue(index.entries[0].size + index.sidecar.entries[0].size <= 8 * 1024 ** 3,
        'Combined resource budget exceeded');
    }
    requireValue(render(index).equals(data), 'Asset digest or index mismatch');
    return index;
  } finally {
    rmSync(scratch, {recursive: true, force: true});
  }
}

function checkSidecar(path, verify, record) {
  const index = withFile(path, (fd, size) => validate(fd, size, verify));
  if (verify || !record) return index;
  const {size, crc} = index.entries[0];
  const {hashes, sha256} = record;
  return plan({size, crc, hashes, sha256}).index;
}

async function inspect(input, verify) {
  const packaged = input.endsWith('.qjb');
  if (!packaged && basename(input) !== 'assets.qap') return inspectApp(input, verify);
  if (!packaged) return checkSidecar(input, verify);
  const {data, record} = await packageIndex(input);
  const index = checkSidecar(join(dirname(input), 'assets.qap'), verify, record);
  requireValue(render(index).equals(data), 'Asset digest or index mismatch');
  return index;
}

async function main() {
  const [cmd, input, option, ...args] = process.argv.slice(2);
  const standalone = option === '--assets';
  if (standalone) {
    // A token following -o names a file, even if it looks like an option.
    for (let i = 0; i < args.length; i++) {
      if (args[i] === '-o') i++;
      else if (args[i] === '--mode') throw new UsageError();
    }
  }
  let index;
  if (cmd === 'inspect' || cmd === 'verify') {
    requireValue(standalone && (!args.length || (args.length === 1 &&
      args[0] === (cmd === 'inspect' ? '--json' : '--portable'))), 'Expected --assets');
    index = await inspect(input, cmd === 'verify');
  } else if (standalone) {
    requireValue(cmd === 'pack' && args.length === 2 && args[0] === '-o', 'Expected -o assets.qap');
    index = buildSidecar(input, args[1]);
  } else {
    let external;
    if (cmd === 'compile' && args.length >= 5 && args[1] === '--external') {
      external = args[2];
      args.splice(1, 2);
    }
    // Validate the explicit mode before scanning STORE inputs. Child failures
    // (including ordinary pack errors) keep their original STORE status.
    const mode = args.findIndex((arg, i) => i % 2 && arg === '--mode');
    if (mode >= 0 && (cmd !== 'compile' || mode !== args.length - 4 || args.at(-2) !== '-o' ||
        !['cli', 'gui', 'service'].includes(args[mode + 1])))
      throw new UsageError();
    const modeArgs = mode < 0 ? [] : args.splice(mode, 2);
    const entry = args.length === 5 && args[1] === '--entry';
    requireValue(option === '--store' && (entry || args.length === 3) && args.at(-2) === '-o',
      'Expected --store file [--external file] [--entry script] [--mode cli|gui|service] -o output');
    index = await build(cmd, input, args[0], args.at(-1), entry ? args[2] : undefined, external, modeArgs);
  }
  const [record] = index.entries;
  const side = index.sidecar?.entries[0];
  console.log(JSON.stringify({command: cmd, name: record.name, size: record.size,
    sidecar: side && {store: 'assets.qap', size: side.size, offset: side.offset, zip64: true,
      sha256: cmd === 'inspect' ? undefined : side.sha256},
    offset: record.offset, store: index.external ? 'assets.qap' : 'APE', zip64: index.external,
    compression: 'STORE', readAt: true, stream: true, block: 262144,
    integrity: cmd === 'inspect' ? 'framing-only' : cmd !== 'verify' ? 'written'
      : basename(input) === 'assets.qap' ? 'crc-only' : 'matches-unsigned-qjb',
    sha256: cmd === 'inspect' ? undefined : record.sha256}));
}

try { await main(); }
catch (error) {
  console.error('qaplet: ' + error.message);
  process.exitCode = error instanceof UsageError ? 2 : 1;
}
