// SPDX-License-Identifier: MIT
import {extractSync, inspectSync} from 'qaplet:archive';
import {mkdirSync, renameSync, writeFileSync, existsSync, readFileSync, rmSync} from 'node:fs';

function check(ok, label) {
  if (!ok) throw Error(label);
}
function refuse(action) {
  let error;
  try { action(); } catch (err) { error = err; }
  check(error && !existsSync('partial'), 'expected refusal and cleanup');
  return error;
}
const hashes = JSON.parse(readFileSync('inputs.json', 'utf8'));
for (const field of ['maxEntries', 'maxFileBytes']) {
  const marker = new Error('option getter');
  for (const key of ['maxInputBytes', 'maxDecodedBytes', 'maxDepth', 'maxXzMemoryBytes', 'maxNodes']) {
    const options = {sha256:hashes['ok.zip'], [field]:-1, get [key]() { throw marker; }};
    for (const attempt of [() => inspectSync('ok.zip', options),
                           () => extractSync('ok.zip', 'partial', options)]) {
      const error = refuse(attempt);
      const earlier = key === 'maxInputBytes' || key === 'maxDecodedBytes';
      check(earlier ? error === marker : error instanceof RangeError && error.code === 'ERR_ARCHIVE_LIMIT',
            'validation order ' + field + ' / ' + key);
    }
  }
}
for (const file of ['ok.zip', 'ok.tar', 'ok.tar.gz', 'ok.tar.xz']) {
  const sha256 = hashes[file];
  const found = inspectSync(file, {sha256});
  check(found.files === 2 && found.bytes === 70002, 'inspect ' + file);
  const options = {sha256, maxEntries:2, maxNodes:3};
  const marker = new Error('node getter');
  for (const field of ['maxDepth', 'maxXzMemoryBytes', 'maxBytes']) {
    const error = refuse(() => inspectSync(file, {[field]:-1, get maxNodes() { throw marker; }}));
    check(error instanceof RangeError && error.code === 'ERR_ARCHIVE_LIMIT', 'quota before nodes ' + field);
  }
  check(inspectSync(file, {maxEntries:2}).entries === 2, 'record quota excludes implicit parents');
  for (const maxNodes of [0, 1, 2]) {
    for (const apply of [opts => inspectSync(file, opts),
                         opts => inspectSync(file, {...opts, policy:'target', destination:'partial'}),
                         opts => extractSync(file, 'partial', opts)]) {
      const seen = [];
      const error = refuse(() => apply({...options, maxNodes, onEntry({name}) { seen.push(name); }}));
      check(error instanceof RangeError && error.code === 'ERR_ARCHIVE_LIMIT' &&
            error.entry === (maxNodes ? 'sub/f' : 'a') && !error.cleanupError &&
            seen.join() === (maxNodes ? 'a' : ''), 'implicit parent quota ' + file + ' ' + maxNodes);
    }
  }
  const report = extractSync(file, 'installed', options);
  check(report.sha256 === sha256 && readFileSync('installed/sub/f').length === 70000, file);
  refuse(() => extractSync(file, 'installed', options));
  check(readFileSync('installed/a', 'utf8') === 'ok', 'existing data');
  rmSync('installed', {recursive:true});
  for (const limits of [{maxEntries:1}, {maxBytes:2}, {maxFileBytes:1}, {sha256:'0'.repeat(64)}])
    refuse(() => extractSync(file, 'partial', {...options, ...limits}));
  let visits = 0;
  const mismatch = refuse(() => extractSync(file, 'partial', {
    sha256:'0'.repeat(64), onEntry() { visits++; }
  }));
  check(visits === 0 && /SHA-256 mismatch/.test(mismatch.message), 'Reject before visiting entries');
  const signal = {aborted:false};
  const e = refuse(() => extractSync(file, 'partial', {...options, signal,
    onEntry({name}) { if (name === 'sub/f') signal.aborted = true; }}));
  check(e.name === 'AbortError' && e.code === 'ABORT_ERR' && e.entry === 'sub/f', 'cancel');
  for (const apply of [opts => inspectSync(file, opts), opts => extractSync(file, 'partial', opts)]) {
    for (const limit of [{maxFileBytes:2}, {maxBytes:2}, {maxEntries:1}]) {
      const seen = [];
      const err = refuse(() => apply({sha256, ...limit, onEntry({name}) { seen.push(name); }}));
      check(err instanceof RangeError && err.code === 'ERR_ARCHIVE_LIMIT' &&
            err.entry === 'sub/f' && seen.join() === 'a', 'ordered quota ' + file);
    }
    const reason = Error('first entry refused');
    check(refuse(() => apply({sha256, maxFileBytes:2, onEntry() { throw reason; }})) === reason,
          'first callback must precede second entry quota ' + file);
  }
  refuse(() => extractSync(file, 'partial', {...options, onEntry() { inspectSync(file); }}));
}
for (const file of Object.keys(hashes).filter(x => x.startsWith('bad-'))) {
  refuse(() => extractSync(file, 'partial', {sha256:hashes[file], allowSymlinks:true}));
  check(!existsSync('escape'), 'path boundary');
}
mkdirSync('parent');
refuse(() => extractSync('ok.zip', 'parent/../partial', {sha256:hashes['ok.zip']}));
rmSync('parent', {recursive:true});
const sha256 = hashes['link.tar'];
refuse(() => extractSync('link.tar', 'partial', {sha256}));
check(inspectSync('link.tar', {allowSymlinks:true}).links === 1, 'link read');
if (process.platform !== 'win32') {
  let last = false;
  extractSync('link.tar', 'installed', {allowSymlinks:true, sha256, onEntry({name}) {
    if (name === 'end') {
      last = true;
      check(!existsSync('installed/link'), 'Delayed symlink creation');
    }
  }});
  check(last, 'Expected final entry');
  check(readFileSync('installed/link', 'utf8') === 'ok', 'link');
  rmSync('installed', {recursive:true});
}
if (process.platform !== 'win32') {
  const opts = {sha256:hashes['ok.tar'], onEntry() {
    renameSync('owned', 'moved');
    mkdirSync('owned');
    writeFileSync('owned/marker', 'keep');
    throw Error('stop');
  }};
  refuse(() => extractSync('ok.tar', 'owned', opts));
  check(readFileSync('owned/marker', 'utf8') === 'keep', 'replacement preserved');
  rmSync('owned', {recursive:true});
  rmSync('moved', {recursive:true});
}
console.log('archive ok');
