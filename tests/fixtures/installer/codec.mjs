// SPDX-License-Identifier: MIT
import {createCodec, codecFileSync} from 'qaplet:compression';
import {Buffer} from 'node:buffer';
import * as fs from 'node:fs';

function check(value, message) {
  if (!value) throw Error(message);
}
function rejects(fn, pattern) {
  try { fn(); } catch (error) {
    if (pattern && !pattern.test(error.message)) throw error;
    return error;
  }
  throw Error('Expected codec failure');
}
function transform(mode, input, width, options) {
  const stream = createCodec(mode, options);
  const chunks = [];
  function emit(chunk) {
    check(Buffer.isBuffer(chunk) && chunk.length > 0 && chunk.length <= 32768, 'Output bounds');
    chunks.push(chunk);
  }
  try {
    stream.process(new Uint8Array(), emit);
    for (let i = 0; i < input.length; i += width)
      stream.process(input.subarray(i, i + width), emit);
    stream.finish(emit);
    rejects(() => stream.finish(emit), /closed/);
    return Buffer.concat(chunks);
  } finally { stream.close(); }
}

// Independent gzip -n and xz --check=crc64 vectors for "codec\n".
const gz = Buffer.from('1f8b08000000000000034bce4f494de602002e849d7006000000', 'hex');
const xz = Buffer.from('fd377a585a000004e6d6b4460200210110000000a8708e86010005636f6465630a000000b6c81fce2cbb18ee00011e06c12fa41d1fb6f37d010000000004595a', 'hex');
const largeDictionary = Buffer.from('fd377a585a000004e6d6b446020021011a000000cc9033e9010005636f6465630a000000b6c81fce2cbb18ee00011e06c12fa41d1fb6f37d010000000004595a', 'hex');
rejects(() => transform('xz', largeDictionary, 1), /memory limit/);
// Four full output blocks from one short XZ input.
const zeros = Buffer.from(
  'fd377a585a000004e6d6b4460200210110000000a8708e86e1ffff00585d00006ffdffffa3b7ff47' +
  '3e481572396151b89228e6a38607f9eee41e82d32fc53a3c014bb17ec98a8a4d2fa30dd97fa6e38c' +
  '231153e05918c5758ae277f8b6947f0c6ac0de744964e2e95c53b204d8f7440cab59e43f1e000000' +
  'ebf8c65b549c0b7e00017480800800001bcc4a01b1c467fb020000000004595a', 'hex');
check(transform('xz', zeros, zeros.length, {maxOutputBytes: 131072}).equals(Buffer.alloc(131072)),
      'Multi-block XZ');
rejects(() => transform('xz', zeros, 1, {maxOutputBytes: 131071}), /output limit/);
for (const [mode, data] of [['gunzip', gz], ['xz', xz]]) {
  check(transform(mode, data, 1, {maxOutputBytes: 6}).toString() === 'codec\n', mode);
  rejects(() => transform(mode, data, 1, {maxOutputBytes: 5}), /output limit/);
  rejects(() => transform(mode, data.subarray(0, -1), 7));
  rejects(() => transform(mode, data.subarray(0, 0), 1));
  const corrupt = Buffer.from(data);
  corrupt[corrupt.length - 8] ^= 1;
  rejects(() => transform(mode, corrupt, 5));
  const extra = Buffer.concat([data, Buffer.from([0])]);
  for (const width of [data.length, extra.length])
    rejects(() => transform(mode, extra, width), /Trailing/);
}
rejects(() => createCodec('invalid'), /Unsupported/);
rejects(() => createCodec('xz', {maxOutputBytes: -1}), /maxOutputBytes/);
const empty = transform('gzip', Buffer.alloc(0), 1);
check(transform('gunzip', empty, 1, {maxOutputBytes: 0}).length === 0, 'Empty stream');
rejects(() => transform('gzip', empty, 1, {maxOutputBytes: 1}), /output limit/);

const plain = Buffer.alloc(131072);
for (let i = 0, seed = 42; i < plain.length; ++i) {
  seed = (1664525 * seed + 1013904223) >>> 0;
  plain[i] = seed >>> 24;
}
const compressed = transform('gzip', plain, 4093);
check(compressed.length > 32768, 'Multiple compressed blocks');
check(transform('gunzip', compressed, compressed.length, {maxOutputBytes: plain.length}).equals(plain),
      'Multi-block round trip');

const signal = {aborted: false};
const decoder = createCodec('gunzip', {signal});
let calls = 0;
const error = rejects(() => decoder.process(compressed, () => {
  ++calls;
  rejects(() => decoder.finish(() => {}), /busy/);
  signal.aborted = true;
}));
check(calls === 1 && error.code === 'ABORT_ERR', 'Cancellation boundary');
rejects(() => decoder.process(gz, () => {}), /closed/);
decoder.close();
const stopped = createCodec('gunzip');
rejects(() => stopped.process(gz, () => { throw Error('sink failed'); }), /sink failed/);
rejects(() => stopped.finish(() => {}), /closed/);

// Optional prefix in a private writable directory. Never replace existing files.
if (process.argv[2]) {
  const prefix = process.argv[2];
  const source = prefix + '.raw', target = prefix + '.gz', result = prefix + '.out';
  const files = [];
  function save(path, bytes) {
    fs.writeFileSync(path, bytes, {flag: 'wx'});
    files.push(path);
  }
  try {
    save(source, plain);
    const length = codecFileSync('gzip', source, target);
    files.push(target);
    check(length === fs.readFileSync(target).length, 'Compressed file length');
    rejects(() => codecFileSync('gunzip', target, source));
    check(fs.readFileSync(source).equals(plain), 'Existing destination preserved');
    rejects(() => codecFileSync('gunzip', target, result, {maxOutputBytes: 32768}), /output limit/);
    check(!fs.existsSync(result), 'Partial output removed');
    let polls = 0;
    const signal = {get aborted() { return ++polls === 3; }};
    const cancellation = rejects(() => codecFileSync('gunzip', target, result, {signal}));
    check(cancellation.code === 'ABORT_ERR' && !fs.existsSync(result), 'Cancelled file removed');
    const cwd = process.cwd(), sub = prefix + '.cwd';
    fs.mkdirSync(sub);
    try {
      let checks = 0;
      const move = {get aborted() {
        if (++checks !== 3) return false;
        process.chdir(sub);
        return true;
      }};
      const abort = rejects(() => codecFileSync('gunzip', target, result, {signal: move}));
      check(abort.code === 'ABORT_ERR', 'Cancellation after chdir');
    } finally {
      process.chdir(cwd);
      fs.rmSync(sub, {recursive:true});
    }
    check(!fs.existsSync(result), 'Original partial output removed after chdir');
    const count = codecFileSync('gunzip', target, result);
    files.push(result);
    check(count === plain.length && fs.readFileSync(result).equals(plain), 'File round trip');
    save(prefix + '.xz', xz);
    codecFileSync('xz', prefix + '.xz', prefix + '.txt');
    files.push(prefix + '.txt');
    check(fs.readFileSync(prefix + '.txt').toString() === 'codec\n', 'XZ file');
  } finally {
    for (const file of files) fs.unlinkSync(file);
  }
}
console.log('codec ok');
