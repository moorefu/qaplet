import fs from 'node:fs';
import { arm } from 'host:stream-fault';

fs.writeFileSync('partial.txt', '......');
const stream = fs.createWriteStream(undefined, { fd: fs.openSync('partial.txt', 'r+'), start: 0 });
const order = [];
function checkError(error) {
  if (error?.code !== 'ENOSPC' || typeof error.errno !== 'number' || error.syscall !== 'write' ||
      Object.hasOwn(error, 'path') || Object.hasOwn(error, 'dest')) throw error ?? new Error('Expected write error');
}
await new Promise((resolve, reject) => {
  stream.on('error', error => {
    try { checkError(error); order.push('error'); }
    catch (failure) { reject(failure); }
  });
  stream.on('close', () => { order.push('close'); resolve(); });
  arm();
  stream.write('abcdef', error => {
    try { checkError(error); order.push('callback'); }
    catch (failure) { reject(failure); }
  });
});
if (order.join() !== 'callback,error,close' || stream.bytesWritten !== 2 ||
    fs.readFileSync('partial.txt', 'utf8') !== 'ab....') {
  throw new Error('Partial write result or resource settlement differs');
}
