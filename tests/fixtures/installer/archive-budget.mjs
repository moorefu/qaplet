// SPDX-License-Identifier: MIT
import {configureLimits, inspectSync, extractSync} from 'qaplet:archive';
import {existsSync, readFileSync, statSync} from 'node:fs';
import process from 'node:process';

function check(value, name) {
  if (!value) throw Error(name);
}
function refuse(fn, code = 'ERR_ARCHIVE_LIMIT') {
  try { fn(); } catch (error) {
    check(!existsSync('partial') && error.code === code, code + ' vs ' + error.code + ' ' + error.message);
    return error;
  }
  throw Error('Expected ' + code);
}
const MiB = 1024 * 1024;
const [mode, key, n] = process.argv.slice(2);
const limits = {
  maxInputBytes:1024 * MiB, maxDecodedBytes:3072 * MiB, maxFileBytes:640 * MiB,
  maxEntries:32768, maxDepth:48, maxXzMemoryBytes:32 * MiB
};
const options = {sha256:JSON.parse(readFileSync('inputs.json','utf8'))['ok.tar.xz']};
if (mode === 'forbidden') {
  const invalid = refuse(() => configureLimits({[key]:Number(n)}));
  check(invalid instanceof RangeError && invalid.reason === 'INVALID_LIMIT' &&
        invalid.limitName === key && invalid.actual === Number(n) &&
        invalid.limit === Number(n) - 1, 'build ceiling ' + key);
  check(refuse(() => configureLimits({})).reason === 'CONFIG_SEALED', 'sealed');
} else if (mode === 'nodes') {
  try { configureLimits({maxNodes:1}); throw Error('maxNodes accepted'); }
  catch (error) { check(error instanceof TypeError, 'operation-only option'); }
  refuse(() => inspectSync('ok.tar', {maxNodes:-1}));
  refuse(() => configureLimits({}));
} else if (mode === 'reentry') {
  configureLimits({get maxEntries() {
    check(refuse(() => inspectSync('ok.tar')).reason === 'CONFIGURING', 'config in progress');
    check(refuse(() => configureLimits({})).reason === 'CONFIG_SEALED', 'sealed');
    return 1;
  }});
  for (const file of ['ok.tar', 'ok.zip']) {
    const error = refuse(() => inspectSync(file));
    check(error.reason === 'MAX_ENTRIES' && error.actual === 2 && error.limit === 1 &&
          error.entryIndex === (file === 'ok.zip' ? null : 2), 'native record limit');
  }
} else if (mode === 'components') {
  configureLimits({maxDepth:Number(key)});
  const hashes = JSON.parse(readFileSync('components.json', 'utf8'));
  const options = {policy:'target', destination:'partial', allowSymlinks:true};
  for (const [file, sha256] of Object.entries(hashes)) {
    const opts = {...options, sha256};
    const inspect = () => inspectSync(file, opts);
    const extract = () => extractSync(file, 'partial', opts);
    if (process.platform === 'linux') {
      if (file === 'components-32.tar') {
        check(inspect().links === 1 && !existsSync('partial'), '32 target components');
        refuse(() => inspectSync(file, {...opts, maxDepth:31}));
        refuse(() => extractSync(file, 'partial', {...opts, maxDepth:31}));
        check(extractSync(file, 'accepted', opts).links === 1, '32 component extraction');
      } else {
        refuse(inspect);
        refuse(extract);
      }
    } else {
      refuse(inspect, 'ERR_ARCHIVE_LINK_POLICY');
      refuse(extract, 'ERR_ARCHIVE_LINK_POLICY');
    }
  }
} else if (mode === 'large') {
  const profile = configureLimits(limits);
  check(Object.isFrozen(profile), 'mutable instance');
  refuse(() => configureLimits({}));
  for (const name of Object.keys(limits)) {
    check(profile[name] === limits[name], name);
    refuse(() => inspectSync('ok.tar', {[name]:limits[name] + 1}));
  }
  const total = 257 * MiB;
  check(inspectSync('large.gz').bytes === total, 'large decoded file');
  refuse(() => inspectSync('large.gz', {maxDecodedBytes:256 * MiB}));
  refuse(() => inspectSync('large.gz', {maxFileBytes:total - 1}));
  check(inspectSync('large.xz').bytes === 70002, 'larger XZ dictionary');
  refuse(() => inspectSync('large.xz', {maxXzMemoryBytes:16 * MiB}));
  check(inspectSync('many.tar').entries === 12004, 'large inventory');
  check(inspectSync('deep.tar').files === 1, 'depth');
  refuse(() => inspectSync('deep.tar', {maxDepth:32}));
  // Roll back after more than the ordinary Installer fs cleanup quota.
  const sha256 = readFileSync('many.sha','utf8');
  let visited = 0;
  const error = refuse(() => extractSync('many.tar','partial',{
    sha256, maxEntries:12003, onEntry() { visited++; }
  }));
  check(error instanceof RangeError && error.entry === 'entry-12003' && visited === 12003,
        'Ordered rollback beyond default quota');
  console.log('many.tar 12004 entries, removed partial after', visited, 'visits');
} else if (mode === 'default') {
  for (const file of ['large.gz','large.xz','many.tar','deep.tar'])
    refuse(() => inspectSync(file));
  refuse(() => configureLimits(limits));
} else if (mode === 'operation') {
  const small = configureLimits({maxEntries:3, maxFileBytes:70000});
  check(small.maxDecodedBytes === 256 * MiB && !('maxNodes' in small), 'unexpected instance limits');
  refuse(() => inspectSync('ok.tar', {maxNodes:4}));
  for (const bounds of [{maxEntries:1}, {maxEntries:4}, {maxNodes:4}, {maxFileBytes:70001},
                        {maxInputBytes:statSync('ok.tar.xz').size - 1},
                        {maxDecodedBytes:70002}, {maxDepth:1}, {maxXzMemoryBytes:1}])
    refuse(() => extractSync('ok.tar.xz','partial',{...options, ...bounds}));
  const report = inspectSync('ok.tar.xz', {...options, maxInputBytes:statSync('ok.tar.xz').size,
    maxDecodedBytes:statSync('ok.tar').size, maxDepth:2, maxBytes:70002});
  check(report.entries === 2 && report.bytes === 70002, 'exact inclusive limits');
  check(inspectSync('ok.zip', {maxDecodedBytes:70002}).bytes === 70002, 'ZIP payload');
  refuse(() => inspectSync('inner-zip64.zip'), 'ERR_ARCHIVE_FORMAT');
  refuse(() => inspectSync('extra-zip64.zip'), 'ERR_ARCHIVE_FORMAT');
} else throw Error('Unexpected mode');
console.log('budget', mode, key ?? '', 'ok');
