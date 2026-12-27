// SPDX-License-Identifier: MIT
// Offline sample. Every row is exactly 128 UTF-8 bytes including its newline.
import {Buffer} from 'node:buffer';
import {openSync, writeSync, closeSync, unlinkSync} from 'node:fs';
import process from 'node:process';

const stations = ['North Pier', 'Glen Park', 'Hillside', 'West Point', 'Lakeview', 'Richmond'];
const metrics = ['Temp', 'Wind', 'Humidity', 'Pressure'];
const units = ['C', 'm/s', '%', 'hPa'];
const mib = Number(process.argv[3] || 64);
if (!process.argv[2] || !Number.isInteger(mib) || mib < 1 || mib > 64)
  throw Error('Usage: run --compat=node generate.mjs -- <new.jsonl> [1-64 MiB]');
const fd = openSync(process.argv[2], 'wx');
let complete = false;
try {
  const count = mib * 8192;
  for (let base = 0; base < count; base += 512) {
    const rows = [];
    for (let i = base; i < base + 512; ++i) {
      const k = i % metrics.length;
      const value = [16, 2, 55, 1000][k] + ((i * 413 + 83) % 123) / 10;
      const row = JSON.stringify({
        id: i + 1, time: new Date(1790812800000 + i * 1000).toISOString().slice(0, 19).replace('T', ' '),
        station: stations[i % stations.length], metric: metrics[k], reading: value.toFixed(1) + ' ' + units[k],
        state: i % 11 === 3 ? 'Review' : 'Normal'
      });
      if (row.length > 127) throw Error('Row overflow');
      rows.push(row.padEnd(127, ' ') + '\n');
    }
    const data = Buffer.from(rows.join(''));
    for (let at = 0; at < data.length;) {
      const n = writeSync(fd, data, at, data.length - at);
      if (!n) throw Error('Short write');
      at += n;
    }
  }
  complete = true;
  console.log(JSON.stringify({rows: count, bytes: count * 128}));
} finally {
  try { closeSync(fd); }
  finally { if (!complete) unlinkSync(process.argv[2]); }
}
