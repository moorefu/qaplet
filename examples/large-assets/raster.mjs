// SPDX-License-Identifier: MIT
import {createHash} from 'node:crypto';
import {Buffer} from 'node:buffer';
import process from 'node:process';
import {openResource} from 'qaplet:fs';
import index from './index.mjs';
import {writeNew} from './output.mjs';

function number(text, limit) {
  const value = Number(text);
  if (!/^[0-9]+$/.test(text) || !Number.isSafeInteger(value) || value > limit)
    throw new RangeError('Invalid extent');
  return value;
}

async function* crop(source, args) {
  const stride = number(args[0], source.info.size);
  const x = number(args[1], stride);
  const width = number(args[3], Math.min(stride - x, source.info.block));
  if (!stride || !width || source.info.size % stride) throw new Error('Invalid raster width');
  const rows = source.info.size / stride;
  const y = number(args[2], rows);
  const height = number(args[4], rows - y);
  if (!height) throw new Error('Invalid raster height');
  yield Buffer.from('P5\n' + width + ' ' + height + '\n255\n');
  for (let row = y; row < y + height; row++) yield await source.read(row * stride + x, width);
}

async function extract(argv) {
  const positional = argv[0] === '--positional';
  if (positional) argv.shift();
  const [action, ...args] = argv;
  const source = await openResource(index, 'data', {positional});
  try {
    if (action === 'info' && !args.length) return {...source.info, offset: String(source.info.offset)};
    if (action === 'verify' && !args.length) {
      const hash = createHash('sha256');
      for await (const bytes of source.stream()) hash.update(bytes);
      if (hash.digest('hex') !== source.info.sha256) throw new Error('Payload identity mismatch');
      return {verified: source.info.sha256, bytes: source.info.size};
    }
    if (action === 'slice' && args.length === 3) {
      const start = number(args[0], source.info.size);
      const length = number(args[1], source.info.size - start);
      return await writeNew(args[2], source.stream(start, length));
    }
    if (action === 'crop' && args.length === 6)
      return await writeNew(args[5], crop(source, args));
    throw new Error('Expected info, verify, slice OFFSET LENGTH OUTPUT or crop STRIDE X Y WIDTH HEIGHT OUTPUT');
  } finally {
    await source.close();
  }
}

try { console.log(JSON.stringify(await extract(process.argv.slice(2)))); }
catch (error) { console.error(error.message); process.exitCode = 1; }
