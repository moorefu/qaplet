'use strict';
const { writeFileSync } = require('node:fs');
const { Duplex, Transform } = require('node:stream');
const trace = [];
const turn = () => new Promise(resolve => setImmediate(resolve));

class Endpoint extends Duplex {
  _read() {
    this.push('é', 'latin1');
    this.push(null);
  }
  _write(chunk, encoding, done) {
    trace.push(['encoded write', typeof chunk, chunk.toString(), encoding]);
    done();
  }
  _destroy(error, done) {
    trace.push(['destroy', error?.code ?? null]);
    done(error);
  }
}

async function run() {
  const endpoint = new Endpoint({
    encoding: 'latin1', defaultEncoding: 'latin1', decodeStrings: false,
    autoDestroy: false, emitClose: false,
  });
  endpoint.on('data', value => trace.push(['decoded read', typeof value, value]));
  endpoint.on('close', () => trace.push(['unexpected close']));
  await turn();
  trace.push(['half open', endpoint.readableEnded, endpoint.writableEnded, endpoint.destroyed]);
  endpoint.end('é', error => trace.push(['end callback', error?.code ?? null]));
  await turn();
  trace.push(['finished', endpoint.writableFinished, endpoint.destroyed]);
  endpoint.destroy().destroy();
  await turn();
  trace.push(['closed state', endpoint.closed]);

  const problem = Object.assign(new TypeError('transform failure'), {code: 'E_TRANSFORM_FIXTURE'});
  const transform = new Transform({
    transform(chunk, encoding, done) { done(problem); },
    destroy(error, done) { trace.push(['transform destroy', error === problem]); done(error); },
  });
  transform.on('error', error => trace.push(['transform error', error === problem, error.code]));
  transform.on('close', () => trace.push(['transform close', transform.writableFinished, transform.readableEnded]));
  trace.push(['failed write', transform.write('x', error => trace.push(['transform callback', error === problem]))]);
  await turn();

  const controller = new AbortController();
  const reason = Error('abort reason');
  const active = new Duplex({
    signal: controller.signal, emitClose: false,
    read() {},
    write(chunk, encoding, done) { done(); },
  });
  active.on('close', () => trace.push(['unexpected abort close']));
  active.on('error', error => trace.push(['abort', error.name, error.code, error.cause === reason]));
  active.end();
  await turn();
  trace.push(['write side ended', active.writableFinished, active.readableEnded, active.destroyed]);
  controller.abort(reason);
  await turn();
  trace.push(['aborted state', active.destroyed, active.closed, active.readableEnded]);
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
}

run();
