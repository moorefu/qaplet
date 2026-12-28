// SPDX-License-Identifier: MIT
// Canonical single-member STORE. No extraction or general ZIP parsing.
import {Buffer} from 'node:buffer';
import {createHash} from 'node:crypto';
import {readSync, writeSync} from 'node:fs';

const align = 65536;
const block = 262144;
const u32 = 0xffffffff;
const signature = Buffer.from('assets/data');
const hex = bytes => createHash('sha256').update(bytes).digest('hex');
const decimal = n => String(n).padStart(16, '0');

export function requireValue(test, label) {
  if (!test) throw new Error(label);
}

export function read(fd, offset, n) {
  const data = Buffer.alloc(n);
  for (let at = 0; at < n;) {
    const count = readSync(fd, data, at, n - at, BigInt(offset + at));
    requireValue(count > 0, 'Truncated input');
    at += count;
  }
  return data;
}

export function write(fd, data) {
  for (let at = 0; at < data.length;) {
    const count = writeSync(fd, data, at, data.length - at);
    requireValue(count > 0, 'Incomplete output');
    at += count;
  }
}

const table = new Uint32Array(256);
for (let i = 0; i < table.length; ++i) {
  let bits = i;
  for (let j = 0; j < 8; ++j) bits = (bits >>> 1) ^ ((bits & 1) ? 0xedb88320 : 0);
  table[i] = bits;
}

export function scan(fd, start, size) {
  requireValue(Number.isSafeInteger(size) && size > 0 && size <= 8 * 1024 ** 3, 'Expected 1 byte to 8 GiB');
  const hashes = [];
  const hash = createHash('sha256');
  let value = u32;
  for (let at = 0; at < size; at += block) {
    const bytes = read(fd, start + at, Math.min(block, size - at));
    hash.update(bytes);
    hashes.push(hex(bytes));
    for (let i = 0; i < bytes.length; ++i)
      value = table[(bytes[i] ^ value) & 255] ^ (value >>> 8);
  }
  return {size, crc: ~value >>> 0, hashes, sha256: hash.digest('hex')};
}

// APE template bytes are compiler output. Its original ZIP directory stays
// byte-identical and follows the new member. No resource bytes enter the QJB.
export function hostLayout(fd, size) {
  requireValue(size >= 22 && size < 2 ** 31, 'Invalid host extent');
  const end = read(fd, size - 22, 22);
  const count = end.readUInt16LE(8);
  const length = end.readUInt32LE(12);
  const start = end.readUInt32LE(16);
  requireValue(end.readUInt32LE(0) === 0x06054b50 && end.readUInt32LE(4) === 0 &&
    count === end.readUInt16LE(10) && count < 65534 && !end.readUInt16LE(20) &&
    length <= 4 * 1024 ** 2 && start + length === size - 22, 'Expected Qaplet ZIP32 host');
  return {prefix: start, directory: read(fd, start, length), count};
}

function digest(value) {
  return typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
}

// An application index must provide exactly one digest per window.
export function plan(record, host) {
  const layout = layoutPlan(record, host);
  const {hashes, sha256, size} = record;
  requireValue(digest(sha256) && Array.isArray(hashes) &&
    hashes.length === Math.ceil(size / block) && hashes.every(digest), 'Invalid STORE digest table');
  return layout;
}

// Framing-only inspection derives size and CRC from the physical file.
function layoutPlan(record, host) {
  const {prefix, directory, count} = host || {prefix: 0, directory: Buffer.alloc(0), count: 0};
  const external = !host;
  const {size, crc} = record;
  const local = Buffer.alloc(30 + signature.length + (external ? 20 : 0));
  const offset = Math.ceil((prefix + local.length) / align) * align;
  const at = offset - local.length;
  const start = offset + size;
  requireValue(Number.isSafeInteger(size) && size > 0 && size <= 8 * 1024 ** 3, 'Invalid STORE extent');

  requireValue(external || start + directory.length + 79 < 2 ** 31, 'Use external assets.qap');
  local.writeUInt32LE(0x04034b50, 0);
  local.writeUInt16LE(external ? 45 : 20, 4);
  local.writeUInt16LE(33, 12);
  local.writeUInt32LE(crc, 14);
  local.writeUInt32LE(external ? u32 : size, 18);
  local.writeUInt32LE(external ? u32 : size, 22);
  local.writeUInt16LE(signature.length, 26);
  local.writeUInt16LE(external ? 20 : 0, 28);
  local.set(signature, 30);
  const extra = 30 + signature.length;
  if (external) {
    local.writeUInt16LE(1, extra);
    local.writeUInt16LE(16, extra + 2);
    local.writeBigUInt64LE(BigInt(size), extra + 4);
    local.writeBigUInt64LE(BigInt(size), extra + 12);
  }
  const central = Buffer.alloc(46 + signature.length + (external ? 28 : 0));
  central.writeUInt32LE(0x02014b50, 0);
  central.writeUInt16LE(0x32d, 4);
  central.set(local.subarray(4, 30), 6);
  central.writeUInt16LE(external ? 28 : 0, 30);
  central.writeUInt32LE(0x81240000, 38);
  central.writeUInt32LE(external ? u32 : at, 42);
  central.set(signature, 46);
  const dirSize = directory.length + central.length;
  const zip64 = Buffer.alloc(external ? 76 : 0);
  if (external) {
    const pos = 46 + signature.length;
    central.set(local.subarray(extra), pos);
    central.writeUInt16LE(24, pos + 2);
    central.writeBigUInt64LE(BigInt(at), pos + 20);
    zip64.writeUInt32LE(0x06064b50, 0);
    zip64.writeBigUInt64LE(44n, 4);
    zip64.writeUInt16LE(45, 12);
    zip64.writeUInt16LE(45, 14);
    zip64.writeBigUInt64LE(1n, 24);
    zip64.writeBigUInt64LE(1n, 32);
    zip64.writeBigUInt64LE(BigInt(dirSize), 40);
    zip64.writeBigUInt64LE(BigInt(start), 48);
    zip64.writeUInt32LE(0x07064b50, 56);
    zip64.writeBigUInt64LE(BigInt(start + dirSize), 64);
    zip64.writeUInt32LE(1, 72);
  }
  const footer = Buffer.alloc(22);
  footer.writeUInt32LE(0x06054b50, 0);
  footer.writeUInt16LE(count + 1, 8);
  footer.writeUInt16LE(count + 1, 10);
  footer.writeUInt32LE(external ? u32 : dirSize, 12);
  footer.writeUInt32LE(external ? u32 : start, 16);
  const trailer = Buffer.concat([central, zip64, footer]);
  const index = {version: 1, external, entries: [{name: 'data', offset: decimal(offset), header: hex(local),
    headerBytes: local.length, ...record}], length: decimal(start + directory.length + trailer.length),
    trailer: hex(trailer), trailerBytes: trailer.length};
  return {index, prefix, lead: Buffer.concat([Buffer.alloc(at-prefix), local]), directory, trailer};
}

export function copy(fd, dest, size, digest) {
  const hash = digest && createHash('sha256');
  for (let at = 0; at < size; at += block) {
    const bytes = read(fd, at, Math.min(block, size-at));
    if (hash) hash.update(bytes);
    write(dest, bytes);
  }
  if (hash) requireValue(hash.digest('hex') === digest, 'Asset changed during copy');
}

export function validate(fd, length, verify) {
  requireValue(Number.isSafeInteger(length) && length > align + 183, 'Invalid assets.qap size');
  const local = read(fd, 0, align);
  const size = length - align - 183;
  const crc = local.readUInt32LE(align - 61 + 14);
  const layout = layoutPlan({size, crc});
  requireValue(local.equals(layout.lead) && read(fd, align + size, 183).equals(layout.trailer),
    'Invalid STORE framing or ZIP64 extent');
  if (!verify) return layout.index;
  const record = scan(fd, align, size);
  requireValue(record.crc === crc, 'Invalid STORE CRC');
  return plan(record).index;
}

// The compiler appends qaplet/app.qjb immediately before assets/data.
// Only take a bounded copy of the alleged QJB. The ordinary CLI must
// validate it, then regenerate the exact host before trusting any layout.
export function extract(fd, size, dest) {
  const {directory} = hostLayout(fd, size);
  const name = Buffer.from('qaplet/app.qjb');
  const at = directory.length - (46 + signature.length) - (46 + name.length);
  requireValue(at >= 0 && directory.readUInt32LE(at) === 0x02014b50 &&
    directory.subarray(at + 46, at + 46 + name.length).equals(name), 'Expected embedded STORE application');
  const start = directory.readUInt32LE(at + 42) + 30 + name.length;
  const length = directory.readUInt32LE(at + 24);
  requireValue(length > 0 && length <= 16 * 1024 ** 2 && start + length <= size,
    'Invalid embedded QJB extent');
  for (let pos = 0; pos < length; pos += block)
    write(dest, read(fd, start + pos, Math.min(block, length - pos)));
}

// Require the matching builder. This also catches duplicate ZIP names,
// stale templates, alternate headers and gaps, without executing the input.
export function validateEmbedded(fd, size, template, length, claims, verify) {
  const host = hostLayout(template, length);
  const {prefix, directory} = host;
  const record = {size: claims.size, crc: claims.crc, hashes: claims.hashes, sha256: claims.sha256};
  const {index, lead, trailer} = plan(record, host);
  const offset = prefix + lead.length;
  const tail = offset + record.size;
  requireValue(Number.isInteger(record.crc) && record.crc >= 0 && record.crc <= u32 &&
    size === Number(index.length) && read(fd, prefix, lead.length).equals(lead) &&
    read(fd, tail, directory.length).equals(directory) &&
    read(fd, tail + directory.length, trailer.length).equals(trailer), 'Invalid APE STORE framing');
  for (let pos = 0; pos < prefix; pos += block) {
    const n = Math.min(block, prefix - pos);
    requireValue(read(fd, pos, n).equals(read(template, pos, n)), 'Expected matching APE host');
  }
  return verify ? plan(scan(fd, offset, record.size), host).index : index;
}
