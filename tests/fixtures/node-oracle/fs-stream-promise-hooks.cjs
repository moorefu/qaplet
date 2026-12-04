'use strict';
const fs = require('node:fs');

(async () => {
  fs.writeFileSync('file', 'data');
  const handle = await fs.promises.open('file');
  const stream = handle.createReadStream();
  const result = { closed: false, getterCalls: 0 };
  stream.on('close', () => { result.closed = true; });
  stream.on('error', error => { result.streamError = error.message; });
  const original = Object.getOwnPropertyDescriptor(Promise.prototype, 'constructor');
  Object.defineProperty(Promise.prototype, 'constructor', { configurable: true, get() {
    result.getterCalls++;
    throw new Error('guest Promise constructor');
  } });
  let closing;
  try { closing = handle.close(); }
  catch (error) { result.synchronousError = error.message; }
  finally { Object.defineProperty(Promise.prototype, 'constructor', original); }
  if (closing) {
    try { await closing; }
    catch (error) { result.asynchronousError = error.message; }
  }
  await new Promise(resolve => setImmediate(resolve));
  result.descriptorRetired = handle.fd === -1;
  fs.writeFileSync('result.json', JSON.stringify(result) + '\n');
})();
