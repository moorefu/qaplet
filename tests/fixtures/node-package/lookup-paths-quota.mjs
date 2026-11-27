import { Buffer } from 'node:buffer';
import { createRequire } from 'node:module';
import path from 'node:path';
import { act } from 'host:package';

const require = createRequire(import.meta.url);
const relative = './plain.mjs';
const absolute = path.join(import.meta.dirname, 'plain.mjs');

function checkPaths(resolve) {
  const paths = resolve.paths(relative);
  if (paths.length !== 1 || paths[0] !== import.meta.dirname ||
      resolve.paths(absolute)[0] !== path.join(import.meta.dirname, 'node_modules') ||
      resolve(relative) !== absolute) {
    throw Error('normal relative and absolute lookup paths');
  }
}

checkPaths(require.resolve);
const filenameBytes = Buffer.byteLength(import.meta.filename) + 1;
const room = Math.floor(filenameBytes * 1.5);
const buffers = [];
while (act('native-room') > room && buffers.length < 4096) buffers.push(Buffer.alloc(1));
if (!buffers.length || act('native-room') > room || act('native-room') < filenameBytes) {
  throw Error('native pressure did not reach fixture range');
}

for (const [label, lookup] of [
  ['relative', () => require.resolve.paths(relative)],
  ['absolute', () => require.resolve.paths(absolute)],
  ['createRequire', () => createRequire(import.meta.url)],
]) {
  let error;
  try { lookup(); } catch (caught) { error = caught; }
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') {
    throw Error(`${label} lookup must throw the native quota error: ${error?.code}`);
  }
  act('quota');
}

buffers.length = 0;
checkPaths(require.resolve);
checkPaths(createRequire(import.meta.url).resolve);
act('observe');
