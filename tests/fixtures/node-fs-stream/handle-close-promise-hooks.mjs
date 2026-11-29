import fs from 'node:fs';
import { open } from 'node:fs/promises';

async function verifyClose(startClose) {
  const handle = await open('handle.txt');
  const fd = handle.fd;
  const stream = handle.createReadStream();
  const constructor = Object.getOwnPropertyDescriptor(Promise.prototype, 'constructor');
  const species = Object.getOwnPropertyDescriptor(Promise, Symbol.species);
  let getterCalls = 0;
  let closing;
  const poison = { configurable: true, get() {
    getterCalls++;
    throw new Error('Guest Promise constructor or species getter ran during close');
  } };

  await new Promise((resolve, reject) => {
    let completed = false;
    const watchdog = setTimeout(() => complete(new Error('Stream close remained pending')), 1000);
    function complete(error) {
      if (completed) return;
      completed = true;
      clearTimeout(watchdog);
      Object.defineProperty(Promise.prototype, 'constructor', constructor);
      Object.defineProperty(Promise, Symbol.species, species);
      if (error) reject(error);
      else resolve();
    }
    stream.once('error', complete);
    stream.once('close', () => complete());
    setImmediate(() => {
      Object.defineProperty(Promise.prototype, 'constructor', poison);
      Object.defineProperty(Promise, Symbol.species, poison);
      try {
        closing = startClose(handle, stream);
        if (handle.close() !== closing) throw new Error('Concurrent close returned another Promise');
      } catch (error) {
        complete(error);
      }
    });
  });
  if (getterCalls || !(closing instanceof Promise) || Object.hasOwn(closing, 'constructor'))
    throw new Error('Close did not return an ordinary Promise');
  await closing;
  if (!stream.closed || handle.fd !== -1) throw new Error('Stream or FileHandle remained open');
  try {
    fs.readSync(fd, Buffer.alloc(1));
    throw new Error('FileHandle descriptor remains usable');
  } catch (error) {
    if (error.code !== 'EBADF') throw error;
  }
}

fs.writeFileSync('handle.txt', 'abc');
await verifyClose(handle => handle.close());
await verifyClose((handle, stream) => {
  stream.destroy();
  return handle.close();
});
