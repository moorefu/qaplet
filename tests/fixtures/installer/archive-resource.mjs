// SPDX-License-Identifier: MIT
import {inspectSync, extractSync} from 'qaplet:archive';
import {openResource} from 'qaplet:fs';
import {existsSync, rmSync} from 'node:fs';
import index from './asset-index.mjs';
import process from 'node:process';

function check(condition, what) {
  if (!condition) throw Error(what);
}
function refuse(fn, code) {
  try { fn(); } catch (e) {
    check(!existsSync('partial') && (code ? e.code === code : e instanceof TypeError),
          'Expected ' + code + ', got ' + e.code + ' ' + e.message);
    return e;
  }
  throw Error('Unexpected success ' + code);
}

const reader = await openResource(index, 'data');
try {
  const sha256 = reader.info.sha256;
  if (process.argv[2] === 'corrupt') {
    let visits = 0;
    refuse(() => extractSync(reader, 'partial', {sha256, onEntry(){ visits++; }}),
           'ERR_QAPLET_RESOURCE_INTEGRITY');
    check(!visits, 'Visited before authentication');
  } else {
    refuse(() => inspectSync({...reader}));
    refuse(() => extractSync(reader,'partial',{}), 'ERR_ARCHIVE_DIGEST');
    refuse(() => extractSync(reader,'partial',{sha256:'0'.repeat(64)}), 'ERR_ARCHIVE_DIGEST');
    const before = reader.resourceUsage().readBytes;
    const limit = refuse(() => inspectSync(reader,{maxInputBytes:1}), 'ERR_ARCHIVE_LIMIT');
    check(limit.reason === 'MAX_INPUT_BYTES' && limit.actual > 1 && limit.format === null &&
          limit.measurement === 'inputBytes' && limit.entryIndex === null, 'resource input limit');
    check(reader.resourceUsage().readBytes === before, 'oversized preflight read');
    const pending = reader.read(0n, 5n);
    refuse(() => inspectSync(reader), 'ERR_QAPLET_LIMIT');
    await pending;
    let checks = 0;
    const digestAbort = refuse(() => extractSync(reader,'partial',{sha256,
      signal:{get aborted() { return ++checks > 3; }}}), 'ABORT_ERR');
    check(checks === 4 && digestAbort.entry === null, 'Cancellation during digest');
    let started = false, seen = 0;
    const blockAbort = refuse(() => extractSync(reader,'partial',{sha256,
      onEntry(){ started = true; },
      signal:{get aborted(){return started && ++seen > 4;}}}), 'ABORT_ERR');
    check(started && blockAbort.name === 'AbortError' && blockAbort.entry === 'data',
          'Missing active entry on cancellation');
    check(!reader.resourceUsage().active, 'Interrupted block retained');
    const reason = new Error('visit');
    try { inspectSync(reader,{onEntry(){throw reason;}}); }
    catch (e) { check(e === reason, 'exception identity'); }
    const report = extractSync(reader, 'installed', {sha256, onEntry() {
      refuse(() => inspectSync(reader), 'ERR_QAPLET_LIMIT');
    }});
    check(report.entries === 2 && report.bytes === 1048577 && report.sha256 === sha256, 'retry');
    rmSync('installed', {recursive:true});
    let close;
    inspectSync(reader, {onEntry(){close ??= reader.close();}});
    await close;
    refuse(() => inspectSync(reader), 'ERR_QAPLET_RESOURCE_CLOSED');
  }
} finally {
  await reader.close();
}
const usage = reader.resourceUsage();
check(!usage.active && !usage.cachedBytes && !usage.inFlightBytes &&
      usage.peakInFlightBytes <= 32768, 'reader leak');
console.log(JSON.stringify(usage));
