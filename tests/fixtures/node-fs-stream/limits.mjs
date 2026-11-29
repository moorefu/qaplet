import fs from 'node:fs';

function checkLimit(action) {
  try {
    action();
    throw new Error('Expected resource limit');
  } catch (error) {
    if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
  }
}
function closeResult(stream) {
  return new Promise((resolve, reject) => {
    stream.on('error', reject);
    stream.on('close', resolve);
  });
}
async function readRefusal(stream) {
  let failure;
  await new Promise(resolve => {
    stream.on('error', error => { failure = error; });
    stream.on('close', resolve);
    stream.resume();
  });
  checkLimit(() => { throw failure; });
}

fs.writeFileSync('data.txt', 'abcde');
const first = fs.openSync('data.txt', 'r');
const second = fs.openSync('data.txt', 'r');
await readRefusal(fs.createReadStream('data.txt'));
fs.closeSync(first);
fs.closeSync(second);

const left = fs.createWriteStream(undefined, { fd: fs.openSync('left.txt', 'w'), highWaterMark: 1 });
const right = fs.createWriteStream(undefined, { fd: fs.openSync('right.txt', 'w'), highWaterMark: 1 });
const leftClosed = closeResult(left);
const rightClosed = closeResult(right);
checkLimit(() => fs.createReadStream('data.txt'));
checkLimit(() => left.write('123456789'));
if (left.write('123456') !== false) throw new Error('Accepted write skipped backpressure');
checkLimit(() => right.write('123456'));
if (left.writableLength !== 6 || right.writableLength !== 0) {
  throw new Error('Resource limit changed the stream queue');
}
left.end();
await leftClosed;
right.end('abcdef');
await rightClosed;
if (fs.readFileSync('left.txt', 'utf8') !== '123456' || fs.readFileSync('right.txt', 'utf8') !== 'abcdef') {
  throw new Error('Writes did not recover after queue admission rejection');
}

for (const highWaterMark of [65, 4097]) {
  const fd = fs.openSync('data.txt', 'r');
  await readRefusal(fs.createReadStream(undefined, { fd, highWaterMark }));
  try {
    fs.readSync(fd, Buffer.alloc(1));
    throw new Error('Rejected read retained its descriptor');
  } catch (error) {
    if (error.code !== 'EBADF') throw error;
  }
}

const chunks = [];
const reader = fs.createReadStream(undefined, { fd: fs.openSync('data.txt', 'r'), highWaterMark: 7 });
const closed = closeResult(reader);
reader.on('data', data => chunks.push(data.toString()));
await closed;
if (chunks.length !== 1 || chunks[0] !== 'abcde') {
  throw new Error('Native block size split one file read result into public chunks');
}
