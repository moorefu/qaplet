import fs from 'node:fs';

for (const factory of [fs.createReadStream, fs.createWriteStream]) {
  for (const options of [{ fs: {} }, { windowsHandle: 1n }]) {
    try {
      factory('must-not-open.txt', options);
      throw new Error('Unsupported file stream option was accepted');
    } catch (error) {
      if (!(error instanceof TypeError) || error.code !== 'ERR_QAPLET_UNSUPPORTED') throw error;
    }
  }
}
try {
  fs.createWriteStream('must-not-open.txt', { flush: true });
  throw new Error('Unsupported fsync was accepted');
} catch (error) {
  if (!(error instanceof TypeError) || error.code !== 'ERR_QAPLET_UNSUPPORTED') throw error;
}
