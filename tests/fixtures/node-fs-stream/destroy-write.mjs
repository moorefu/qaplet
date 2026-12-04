import fs from 'node:fs';
import { onEvent } from 'qaplet:events';
import { arm, release } from 'host:stream-fault';

fs.writeFileSync('destroyed.txt', '......');
const stream = fs.createWriteStream(undefined, { fd: fs.openSync('destroyed.txt', 'r+'), start: 0 });
const closed = new Promise((resolve, reject) => {
  stream.on('error', reject);
  stream.on('close', resolve);
});
onEvent(() => {
  stream.destroy();
  if (stream.closed) throw new Error('Close overtook the in-flight write');
  release();
});
arm();
stream.write('abcdef');
await closed;
const contents = fs.readFileSync('destroyed.txt', 'utf8');
if (contents !== 'abcdef' || stream.bytesWritten !== 6 || !stream.closed) {
  throw new Error('Destroyed write reported ' + stream.bytesWritten + ' bytes and left ' + contents);
}
