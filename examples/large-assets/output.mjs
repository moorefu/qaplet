// SPDX-License-Identifier: MIT
import {closeSync, fsyncSync, openSync, unlinkSync, writeSync} from 'node:fs';
import {createHash} from 'node:crypto';

// A private, stable working directory is required. Consume output only on success.
export async function writeNew(path, chunks, expected) {
  const hash = createHash('sha256');
  let size = 0;
  const fd = openSync(path, 'wx', 0o600);
  try {
    try {
      for await (const bytes of chunks) {
        hash.update(bytes);
        for (let done = 0; done < bytes.length;) {
          const n = writeSync(fd, bytes, done, bytes.length - done, null);
          if (!n) throw new Error('Incomplete write');
          done += n;
        }
        size += bytes.length;
      }
      const sha256 = hash.digest('hex');
      if (expected && expected !== sha256) throw new Error('Output integrity mismatch');
      fsyncSync(fd);
      return {size, sha256};
    } finally {
      closeSync(fd);
    }
  } catch (error) {
    unlinkSync(path);
    throw error;
  }
}
