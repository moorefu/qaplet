// SPDX-License-Identifier: MIT
import { closeSync as close, rmSync as remove, writeFileSync as write } from 'node:fs';
export { fsyncSync, lstatSync, openSync, readFileSync, renameSync } from 'node:fs';

import { lockSync as lock } from 'qaplet:fs';
export { mkdtempSync, replaceSync, syncDirectorySync } from 'qaplet:fs';

export const fault = {};
export function lockSync(path) {
  const handle = lock(path);
  return {
    close() {
      handle.close();
      if (fault.unlock) throw fault.unlock;
    }
  };
}

export function writeFileSync(fd, data) {
  if (fault.write) {
    write(fd, 'partial');
    throw fault.write;
  }
  write(fd, data);
}

export function closeSync(fd) {
  close(fd);
  if (fault.close) throw fault.close;
}

export function rmSync(path, options) {
  remove(path, options);
  if (fault.cleanup && !fault.skipCleanup) throw fault.cleanup;
  if (fault.skipCleanup) --fault.skipCleanup;
}
