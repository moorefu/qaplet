/* SPDX-License-Identifier: MIT */
import {checkRaw, route} from 'host:tty';
import {createInterface} from 'node:readline';

const {stdin, stdout} = process;
const rl = createInterface({input: stdin, terminal: true, escapeCodeTimeout: 500});
checkRaw();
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
