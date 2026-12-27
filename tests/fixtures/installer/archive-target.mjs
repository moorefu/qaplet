// SPDX-License-Identifier: MIT
import {extractSync, inspectSync} from 'qaplet:archive';
import {symlinkSync, readlinkSync} from 'qaplet:fs';
import {mkdirSync, existsSync, readFileSync, writeFileSync, rmSync, unlinkSync} from 'node:fs';

function check(ok, label) {
  if (!ok) throw Error(label);
}
const hashes = JSON.parse(readFileSync('inputs.json', 'utf8'));
const dest = 'partial';
function options(file) {
  return {sha256:hashes[file], policy:'target', allowSymlinks:true};
}
function refuse(action, code, entry) {
  try { action(); } catch (e) {
    check(!existsSync(dest), 'leaked destination');
    if (e.code !== code || e.entry !== entry)
      throw Error('Expected ' + code + ' ' + entry + ', got ' + e.code + ' ' + e.entry + ' ' + e.message);
    return;
  }
  throw Error('Expected ' + code + ' ' + entry);
}
function both(file, code, entry, overrides = {}) {
  const opts = {...options(file), ...overrides};
  refuse(() => inspectSync(file, {...opts, destination:dest}), code, entry);
  refuse(() => extractSync(file, dest, opts), code, entry);
}
function accept(file, verify) {
  const opts = options(file);
  const seen = inspectSync(file, {...opts, destination:dest});
  check(!existsSync(dest), 'inspection residue');
  const made = extractSync(file, dest, opts);
  check(JSON.stringify(seen) === JSON.stringify(made), 'inspection parity ' + file);
  check(!existsSync(dest + '/.qaplet-case'), 'probe residue');
  verify(made);
  rmSync(dest, {recursive:true});
}

// Verify the actual volume independently of the reader.
writeFileSync('case-probe', 'x');
const sensitive = !existsSync('CASE-PROBE');
unlinkSync('case-probe');
const linux = process.platform === 'linux';
const item = 'pkg/a/item', alias = 'pkg/b/alias';
check(inspectSync('simple.tar', {allowSymlinks:true}).entries === 2, 'portable simple');
both('relative.tar', 'ERR_ARCHIVE_LINK_POLICY', alias, {policy:'portable'});
both('case.tar', 'ERR_ARCHIVE_CASE_CONFLICT', 'pkg/a/Item', {policy:'portable'});
both('relative.tar', 'ERR_ARCHIVE_LINK_POLICY', alias, {allowSymlinks:false});
both('duplicate.tar', 'ERR_ARCHIVE_CONFLICT', item);
both('traversal.tar', 'ERR_ARCHIVE_PATH', 'pkg/../escape');
both('absolute.tar', 'ERR_ARCHIVE_PATH', '/escape');
both('bad-path.zip', 'ERR_ARCHIVE_PATH', '../escape');
both('case.tar', 'ERR_ARCHIVE_LIMIT', 'pkg/a/Item', {maxEntries:1});
both('case.tar', 'ERR_ARCHIVE_LIMIT', item, {maxBytes:0});
both('case.tar', 'ERR_ARCHIVE_LIMIT', item, {maxFileBytes:0});
both('case.tar', 'ERR_ARCHIVE_POLICY', null, {policy:'unknown'});
both('case.tar', 'ERR_ARCHIVE_DIGEST', null, {sha256:'0'.repeat(64)});
both('case.tar', 'ERR_ARCHIVE_DIGEST', null, {sha256:undefined});
both('case.tar', 'ABORT_ERR', null, {signal:{aborted:true}});
const signal = {aborted:false};
refuse(() => extractSync('case.tar', dest, {...options('case.tar'), signal,
  onEntry() { signal.aborted = true; }}), 'ABORT_ERR', item);
mkdirSync('existing');
writeFileSync('existing/marker', 'keep');
for (const action of [
  () => inspectSync('case.tar', {...options('case.tar'), destination:'existing'}),
  () => extractSync('case.tar', 'existing', options('case.tar'))
]) {
  let failed = false;
  try { action(); } catch { failed = true; }
  check(failed && readFileSync('existing/marker', 'utf8') === 'keep', 'preserve existing');
}
rmSync('existing', {recursive:true});
accept('ok.tar', report => check(report.caseSensitive === (linux && sensitive), 'actual target'));
if (linux && sensitive) {
  accept('case.tar', r => check(r.files === 2 && existsSync(dest + '/pkg/a/Item') &&
      existsSync(dest + '/' + item), 'case pair'));
  accept('siblings.tar', () => check(readFileSync(dest + '/pkg/A/item', 'utf8') === 'y' &&
      readFileSync(dest + '/' + item, 'utf8') === 'x', 'implicit parents'));
} else {
  both('case.tar', 'ERR_ARCHIVE_CASE_CONFLICT', 'pkg/a/Item');
  both('siblings.tar', 'ERR_ARCHIVE_CASE_CONFLICT', 'pkg/A/item');
}
if (linux) {
  accept('relative.tar', r => check(r.links === 1 && readlinkSync(dest + '/' + alias) === '../a/item' &&
      readFileSync(dest + '/' + alias, 'utf8') === 'x', 'relative link'));
  accept('chain.tar', r => check(r.links === 3 && readFileSync(dest + '/' + alias, 'utf8') === 'x', 'chain'));
  for (const name of ['dangling', 'wrong-case'])
    both(name + '.tar', 'ERR_ARCHIVE_LINK_MISSING', alias);
  for (const name of ['drive', 'absolute-link', 'separator', 'empty-component', 'through-file'])
    both(name + '.tar', 'ERR_ARCHIVE_LINK_TARGET', alias);
  for (const name of ['escape', 'pivot'])
    both(name + '.tar', 'ERR_ARCHIVE_LINK_ESCAPE', alias);
  both('cycle.tar', 'ERR_ARCHIVE_LINK_CYCLE', 'pkg/a/x');
  both('long.tar', 'ERR_ARCHIVE_LIMIT', 'x32');
  both('write-through.tar', 'ERR_ARCHIVE_CONFLICT', 'pkg/b/data');
  both('reverse.tar', 'ERR_ARCHIVE_CONFLICT', 'pkg/a');

  mkdirSync('outside');
  writeFileSync('outside/marker', 'keep');
  symlinkSync('outside', 'indirect');
  refuse(() => extractSync('relative.tar', 'indirect/new', options('relative.tar')),
    'ERR_ARCHIVE_DESTINATION', null);
  check(!existsSync('outside/new'), 'destination parent link');
  refuse(() => extractSync('relative.tar', dest, {...options('relative.tar'), onEntry({name}) {
    if (name === item) symlinkSync('../indirect', dest + '/pkg');
  }}), 'ERR_ARCHIVE_OUTPUT', item);
  check(!existsSync('outside/a'), 'existing parent link');
  refuse(() => extractSync('relative.tar', dest, {...options('relative.tar'), onEntry({name}) {
    if (name === alias) {
      unlinkSync(dest + '/' + item);
      symlinkSync('../../../indirect/marker', dest + '/' + item);
    }
  }}), 'ERR_ARCHIVE_OUTPUT', item);
  check(readFileSync('outside/marker', 'utf8') === 'keep', 'outside preserved');
  unlinkSync('indirect');
  rmSync('outside', {recursive:true});
} else {
  both('relative.tar', 'ERR_ARCHIVE_LINK_POLICY', alias);
  both('simple.tar', 'ERR_ARCHIVE_LINK_POLICY', 'pkg/a/alias');
}
check(!existsSync('escape'), 'no outside write');
console.log('archive target ok', process.platform, sensitive);
