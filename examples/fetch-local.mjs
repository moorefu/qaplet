// SPDX-License-Identifier: MIT
// Run with a local JSON service. The M4.1 internal transport has no Fetch
// binding yet. A runtime with Fetch can exercise this example independently.
import process from 'node:process';

const port = Number(process.argv[2]);
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error('Usage: fetch-local.mjs PORT');
}
if (typeof fetch !== 'function') throw new Error('This runtime does not provide Fetch yet');
const response = await fetch(`http://127.0.0.1:${port}/hello`, {
  redirect: 'error',
  signal: AbortSignal.timeout(5000),
});
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const data = await response.json();
console.log(data.message);
