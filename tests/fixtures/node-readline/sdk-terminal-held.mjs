/* SPDX-License-Identifier: MIT */
import {checkRaw, route} from 'host:tty';
import {createInterface} from 'node:readline';
import {Writable} from 'node:stream';

const {stdin, stdout} = process;
if (route === 'raw-rollback') stdin.setRawMode(true);
const rl = route === 'raw-rollback' ? undefined :
  createInterface({input: stdin, terminal: true, escapeCodeTimeout: 500});
checkRaw();
if (route === 'raw-rollback') {
  const output = new Writable({write(_chunk, _encoding, done) { done(); }});
  const refusal = new Error('refused output attachment');
  output.on('newListener', name => { if (name === 'resize') throw refusal; });
  let raised;
  try { createInterface({input: stdin, output, terminal: true}); }
  catch (error) { raised = error; }
  if (raised !== refusal || !stdin.isRaw || stdin.listenerCount('keypress') || stdin.listenerCount('data'))
    throw new Error('Interface setup changed the borrowed raw input');
  stdin.setRawMode(false);
  output.end();
}
if (route === 'exception') throw new Error('readline terminal fixture exception');
if (route === 'exit') process.exit(17);
if (route === 'failed') {
  process.nextTick(function again() { process.nextTick(again); });
}
if (route === 'natural') {
  rl.close();
  rl.close();
  if (stdin.isRaw || ['data', 'keypress', 'end', 'close', 'newListener', 'removeListener', 'error']
    .some(name => stdin.listenerCount(name))) throw new Error('Readline close retained input state');
}
if (route === 'readline-records') {
  let pasted = false;
  stdin.on('keypress', function paste(text, key) {
    if (key.name !== 'paste') return;
    if (text !== '中e\u0301🙂' || rl.line !== text || rl.cursor !== 5)
      throw new Error('Native Console paste ' + JSON.stringify([text, rl.line, rl.cursor]));
    pasted = true;
    stdin.removeListener('keypress', paste);
  });
  rl.once('line', text => {
    if (!pasted || text !== '中e\u0301🙂') throw new Error('Native Console paste was not delivered');
    rl.close();
    stdout.write('readline:console-records=' + text + '\n');
  });
}
