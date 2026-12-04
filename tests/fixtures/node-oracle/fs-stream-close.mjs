import fs from 'node:fs';

fs.writeFileSync('input.txt', 'data');
const fd = fs.openSync('input.txt', 'r');
const reader = fs.createReadStream(undefined, { fd, autoClose: false });
const closing = [];
reader.on('close', () => closing.push('close'));
await new Promise((resolve, reject) => {
  reader.on('error', reject);
  reader.close(error => {
    if (error?.code !== 'ERR_STREAM_PREMATURE_CLOSE') reject(new Error('Unexpected early close outcome'));
    else { closing.push('callback'); resolve(); }
  });
});
if (closing.join() !== 'close,callback' || !reader.closed || reader.fd !== null) {
  throw new Error('Explicit read close did not retire the descriptor before its callback');
}

const writer = fs.createWriteStream('output.txt', { autoClose: false });
const drained = [];
writer.on('finish', () => drained.push('finish'));
writer.on('close', () => drained.push('close'));
await new Promise((resolve, reject) => {
  writer.on('error', reject);
  writer.write('payload', error => {
    if (error) reject(error);
    else drained.push('write');
  });
  writer.close(error => {
    if (error) reject(error);
    else { drained.push('callback'); resolve(); }
  });
});
if (drained.join() !== 'write,finish,close,callback' ||
    fs.readFileSync('output.txt', 'utf8') !== 'payload') {
  throw new Error('Explicit write close failed to drain accepted data');
}

const controller = new AbortController();
const reason = new Error('requested cancellation');
controller.abort(reason);
const cancelled = fs.createReadStream('input.txt', { signal: controller.signal });
const aborted = [];
await new Promise((resolve, reject) => {
  cancelled.on('data', () => reject(new Error('Pre-aborted reader delivered data')));
  cancelled.on('error', error => {
    if (error.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== reason) reject(error);
    else aborted.push('error');
  });
  cancelled.on('close', () => { aborted.push('close'); resolve(); });
});
if (aborted.join() !== 'error,close' || cancelled.fd !== null) {
  throw new Error('Abort and close order differs');
}
