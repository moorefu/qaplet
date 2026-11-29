'use strict';
const { stdout, stderr } = require('node:process');
let completed = 0;
let before = 0;
let drained = 0;
let backpressure = false;
stdout.on('drain', () => { drained++; });
for (const byte of [0x41, 0, 0xff]) {
  if (!stdout.write(Buffer.alloc(160 * 1024, byte), error => {
    if (error) throw error;
    completed++;
  })) backpressure = true;
}
process.on('beforeExit', () => {
  if (completed !== 3) throw new Error('beforeExit preceded an accepted write callback');
  if (backpressure && !drained) throw new Error('backpressure was not followed by drain');
  if (before++ === 0) stdout.write(Buffer.from('tail é 中\n'), error => {
    if (error) throw error;
    stderr.write('tail callback\n');
  });
});
