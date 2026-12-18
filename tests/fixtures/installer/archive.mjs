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
for (const file of ['ok.zip', 'ok.tar', 'ok.tar.gz', 'ok.tar.xz']) {
  const sha256 = hashes[file];
  const found = inspectSync(file, {sha256});
  check(found.files === 2 && found.bytes === 70002, 'inspect ' + file);
  const options = {sha256};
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
  check(e.code === 'ABORT_ERR', 'cancel');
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
