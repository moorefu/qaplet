import fs from 'node:fs';

fs.writeFileSync('listeners.txt', 'abc');
const fd = fs.openSync('listeners.txt', 'r');
const stream = fs.createReadStream(undefined, { fd });
const original = () => {};
stream.on('close', original);
try {
  stream.close(() => { throw new Error('Rejected callback was retained'); });
  throw new Error('Expected second listener admission to fail');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
if (stream.listenerCount('error') !== 0 || stream.listeners('close')[0] !== original || stream.destroyed) {
  throw new Error('Rejected close changed listener ownership or destroyed the stream');
}
if (fs.readSync(fd, Buffer.alloc(1)) !== 1) throw new Error('Rejected close invalidated the descriptor');
stream.removeListener('close', original);
await new Promise((resolve, reject) => {
  stream.close(error => {
    if (error?.code !== 'ERR_STREAM_PREMATURE_CLOSE') reject(error ?? new Error('Expected early close'));
    else resolve();
  });
});
if (!stream.closed || stream.listenerCount('error') !== 0 || stream.listenerCount('close') !== 0) {
  throw new Error('Retried close left listeners or the stream live');
}
