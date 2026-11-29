import fs from 'node:fs';
import { open } from 'node:fs/promises';

function closed(stream) {
  return new Promise((resolve, reject) => {
    stream.on('error', reject);
    stream.on('close', resolve);
  });
}
function retired(fd) {
  try {
    fs.readSync(fd, Buffer.alloc(1));
    throw new Error('FileHandle descriptor remains usable');
  } catch (error) {
    if (error.code !== 'EBADF') throw error;
  }
}

fs.writeFileSync('handle.txt', 'abc');
const handle = await open('handle.txt', 'r+');
const fd = handle.fd;
const writer = handle.createWriteStream({ autoClose: false });
const reader = handle.createReadStream({ autoClose: false });
const closures = [closed(writer), closed(reader)];
const first = new Error('prefinish failed');
writer.once('prefinish', () => { throw first; });
await new Promise(resolve => setImmediate(resolve));
const closing = handle.close();
if (handle.close() !== closing) throw new Error('Close did not share the pending Promise');
try {
  await closing;
  throw new Error('Expected the prefinish failure');
} catch (error) {
  if (error !== first) throw error;
}
await Promise.all(closures);
if (!writer.closed || !reader.closed || handle.fd !== -1) throw new Error('Close remained pending');
retired(fd);

const other = await open('handle.txt', 'r+');
const otherFd = other.fd;
const otherReader = other.createReadStream({ autoClose: false });
const otherWriter = other.createWriteStream({ autoClose: false, start: 0 });
const override = () => { throw new Error('Ownership cleanup used a public method override'); };
otherReader.destroy = otherWriter.end = otherWriter.destroy = override;
const otherClosures = [closed(otherReader), closed(otherWriter)];
otherWriter.write('XYZ');
await other.close();
await Promise.all(otherClosures);
retired(otherFd);
if (fs.readFileSync('handle.txt', 'utf8') !== 'XYZ') throw new Error('Handle close failed to drain the write');
