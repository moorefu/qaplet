'use strict';
const { writeFileSync } = require('node:fs');
const { PassThrough, Readable, Writable } = require('node:stream');
const trace = [];
const turn = () => new Promise(resolve => setImmediate(resolve));

async function run() {
  const source = new PassThrough({ objectMode: true });
  let release;
  const slow = new Writable({
    objectMode: true, highWaterMark: 1,
    write(chunk, encoding, done) { trace.push(['slow', chunk]); release = done; }
  });
  const other = new Writable({
    objectMode: true,
    write(chunk, encoding, done) { trace.push(['other', chunk]); done(); }
  });
  for (const [name, dest] of [['slow', slow], ['other', other]]) {
    dest.on('pipe', same => trace.push(['pipe', name, same === source]));
    dest.on('unpipe', same => trace.push(['unpipe', name, same === source]));
  }
  trace.push(['return', source.pipe(slow) === slow, source.pipe(other, { end: false }) === other]);
  source.write(1);
  source.write(2);
  await turn();
  trace.push(['paused', source.isPaused(), source.readableLength]);
  release();
  await turn();
  trace.push(['paused again', source.isPaused(), source.readableLength]);
  trace.push(['unpipe return', source.unpipe(slow) === source, source.unpipe(slow) === source]);
  release();
  source.end(3);
  await turn();
  trace.push(['open destination', other.writableEnded, source.listenerCount('data'),
    slow.listenerCount('error'), other.listenerCount('error')]);
  other.end();
  slow.end();
  await turn();

  const failingSource = new Readable({ objectMode: true, read() { this.push(4); } });
  const error = Object.assign(new TypeError('fixture error'), { code: 'E_PIPE_FIXTURE' });
  const failing = new Writable({ objectMode: true, write(chunk, encoding, done) { done(error); } });
  failing.on('error', actual => trace.push(['error', actual === error, actual.code]));
  failing.on('unpipe', () => trace.push(['error unpipe']));
  failing.on('close', () => trace.push(['error close', failingSource.listenerCount('data')]));
  failingSource.pipe(failing);
  await turn();
  failingSource.destroy();
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
}

run();
