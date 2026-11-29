import fs from 'node:fs';
import { Writable } from 'node:stream';

fs.writeFileSync('output.txt', '......');
const stream = fs.createWriteStream('output.txt', { flags: 'r+', start: 1, highWaterMark: 2 });
if (!(stream instanceof Writable) || stream.writableHighWaterMark !== 2) {
  throw new Error('File writer must use the Writable highWaterMark');
}

let fd;
const order = [];
await new Promise((resolve, reject) => {
  stream.on('error', reject);
  stream.on('open', descriptor => { fd = descriptor; order.push('open'); });
  stream.on('ready', () => order.push('ready'));
  stream.on('drain', () => order.push('drain'));
  stream.on('finish', () => order.push('finish'));
  stream.on('close', () => { order.push('close'); resolve(); });
  if (stream.write('abcdef', error => {
    if (error) { reject(error); return; }
    order.push('write');
    stream.end('21', 'hex', error => {
      if (error) reject(error);
      else order.push('end-callback');
    });
  }) !== false) throw new Error('A queued write crossing the threshold did not apply backpressure');
});

if (order.join() !== 'open,ready,drain,write,end-callback,finish,close' ||
    fs.readFileSync('output.txt', 'utf8') !== '.abcdef!' ||
    stream.bytesWritten !== 7 || !stream.closed || stream.fd !== null) {
  throw new Error('File write data, callback or close order differs');
}
try {
  fs.writeSync(fd, 'x');
  throw new Error('Owned writer descriptor still usable');
} catch (error) {
  if (error.code !== 'EBADF') throw error;
}
