// SPDX-License-Identifier: MIT
import {inspectSync, extractSync} from 'qaplet:archive';
import {existsSync, readFileSync, rmSync, statSync} from 'node:fs';
import process from 'node:process';

function check(ok, label) {
  if (!ok) throw Error(label);
}
const hashes = JSON.parse(readFileSync('inputs.json', 'utf8'));
const partial = 'partial';

function failure(fn, reason, fields = {}, Kind = Error) {
  try { fn(); } catch (error) {
    check(error instanceof Kind && error.code === 'ERR_ARCHIVE_LIMIT' &&
          error.reason === reason && !error.cleanupError && !existsSync(partial),
          reason + ' received ' + JSON.stringify(error));
    for (const key of ['entry','entryIndex','limitName','limit','actual','measurement','format']) {
      check(Object.hasOwn(error, key) && (!Object.hasOwn(fields, key) || error[key] === fields[key]),
            reason + ' ' + key + ' received ' + JSON.stringify(error));
    }
    console.log(JSON.stringify(error));
    return error;
  }
  throw Error('Expected ' + reason);
}

// Run each boundary on a fresh, authenticated extraction as well as inspection.
// Always exercise the reader again after failure, in the same Runtime.
function boundary(file, key, n, reason, measurement, Kind = Error) {
  const sha256 = hashes[file];
  const format = key === 'maxInputBytes' ? null : file.slice(3);
  for (const limit of [0, n - 1, n, n + 1, undefined]) {
    const options = limit === undefined ? {sha256} : {sha256, [key]:limit};
    if (limit < n) {
      const fields = {limitName:key, limit, measurement, format};
      if (limit === n - 1) fields.actual = n;
      failure(() => inspectSync(file, options), reason, fields, Kind);
      failure(() => extractSync(file, partial, options), reason, fields, Kind);
    } else {
      check(inspectSync(file, options).entries === 2, 'inclusive ' + key);
      const signal = {aborted:false};
      let cancelled = false;
      try {
        extractSync(file, partial, {...options, signal, onEntry() { signal.aborted = true; }});
      } catch (error) {
        cancelled = error.code === 'ABORT_ERR' && !error.cleanupError;
      }
      check(cancelled && !existsSync(partial), 'cancel ' + key);
      const made = extractSync(file, partial, options);
      check(made.entries === 2 && made.bytes === 70002 && made.sha256 === sha256 &&
            readFileSync(partial + '/a', 'utf8') === 'ok' &&
            readFileSync(partial + '/sub/f').length === 70000, 'extract ' + key);
      rmSync(partial, {recursive:true});
      check(!existsSync(partial), 'release ' + key);
    }
    check(inspectSync(file).entries === 2, 'recovery ' + key);
  }
}

boundary('ok.tar.gz', 'maxInputBytes', statSync('ok.tar.gz').size, 'MAX_INPUT_BYTES', 'inputBytes');
boundary('ok.tar.gz', 'maxDecodedBytes', statSync('ok.tar').size, 'MAX_DECODED_BYTES', 'decodedBytes');
boundary('ok.tar', 'maxDecodedBytes', statSync('ok.tar').size, 'MAX_DECODED_BYTES', 'decodedBytes');
boundary('ok.zip', 'maxFileBytes', 70000, 'MAX_FILE_BYTES', 'declaredBytes', RangeError);
boundary('ok.tar', 'maxEntries', 2, 'MAX_ENTRIES', 'entries', RangeError);
boundary('ok.tar', 'maxNodes', 3, 'MAX_NODES', 'nodes', RangeError);
boundary('ok.tar', 'maxDepth', 2, 'MAX_DEPTH', 'depth');
boundary('ok.tar', 'maxBytes', 70002, 'MAX_BYTES', 'declaredTotal', RangeError);
const xz = failure(() => inspectSync('ok.tar.xz', {maxXzMemoryBytes:0}), 'MAX_XZ_MEMORY');
check(Number.isSafeInteger(xz.actual) && xz.actual > 1, 'XZ decoder memory requirement');
boundary('ok.tar.xz', 'maxXzMemoryBytes', xz.actual, 'MAX_XZ_MEMORY', 'xzMemoryBytes');
failure(() => inspectSync('ok.zip', {maxDecodedBytes:70001}), 'MAX_DECODED_BYTES',
        {entry:'sub/f', entryIndex:2, actual:70002, measurement:'declaredTotal'});
failure(() => inspectSync('ok.tar', {maxEntries:1, maxFileBytes:2, maxNodes:1}), 'MAX_ENTRIES',
        {entry:'sub/f', entryIndex:2, actual:2}, RangeError);
failure(() => inspectSync('huge.tar'), 'MAX_FILE_BYTES',
        {actual:'9007199254740993', entry:'huge', entryIndex:1, measurement:'declaredBytes'});
for (const n of [767, 768, 769]) {
  for (const format of ['zip','tar']) {
    const file = 'path-' + n + '.' + format;
    if (n === 769) failure(() => inspectSync(file), 'MAX_PATH_BYTES',
                           {format, entryIndex:1, limit:768, actual:769});
    else check(inspectSync(file).entries === 1, file);
  }
}
for (const n of [31, 32, 33]) {
  const expand = () => inspectSync('expand-' + n + '.tar', {allowSymlinks:true});
  if (n === 33) failure(expand, 'MAX_SYMLINK_EXPANSIONS', {entryIndex:33, limit:32, actual:33}, RangeError);
  else check(expand().links === n, 'link expansions');
  if (process.platform === 'linux') {
    const file = 'target-' + n + '.tar';
    const inspect = () => inspectSync(file, {
      sha256:hashes[file], policy:'target', destination:partial, allowSymlinks:true
    });
    if (n === 33) failure(inspect, 'MAX_SYMLINK_COMPONENTS', {entryIndex:2, limit:32, actual:33});
    else check(inspect().links === 1 && !existsSync(partial), 'link components');
  }
}
