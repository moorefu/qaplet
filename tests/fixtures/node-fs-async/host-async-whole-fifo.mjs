import fs from 'node:fs';
import { observe } from 'host:async-files';

async function read(path) {
  const fd = fs.openSync(path, 'r');
  try {
    observe(fd); // The host closes the writer, so the bytes are followed by EOF.
    return await new Promise((resolve, reject) => {
      fs.readFile(fd, 'utf8', (error, value) => error ? reject(error) : resolve(value));
    });
  } finally {
    fs.closeSync(fd);
  }
}

if (await read('budget-fit.fifo') !== 'abcdefghijklmnopqrstuvwx') {
  throw new Error('The FIFO bytes that fit the remaining quota were lost');
}
try {
  await read('budget-overflow.fifo');
  throw new Error('The FIFO exceeded the data limit');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
