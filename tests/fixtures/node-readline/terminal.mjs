/* SPDX-License-Identifier: MIT */
import {createInterface, Interface} from 'node:readline';
import {ReadStream, WriteStream} from 'node:tty';
import {Readable, Writable} from 'node:stream';
import {writeFileSync} from 'node:fs';

const {stdin, stdout} = process;
const oracle = process.argv[2] === 'oracle';
const translatedPaste = process.platform === 'win32' && process.argv[2] === 'console-transport';
process.env.TERM = 'xterm-256color';
if (!(stdin instanceof ReadStream && stdin instanceof Readable &&
      stdout instanceof WriteStream && stdout instanceof Writable) ||
    String(stdout.getWindowSize()) !== '80,24') throw new Error('TTY identity/size');
const rl = createInterface({input: stdin, output: stdout, tabSize: 2, escapeCodeTimeout: 50,
  prompt: 'readline> '});
if (!(rl instanceof Interface && rl.terminal && stdin.isRaw)) throw new Error('Readline raw mode');
const byDefault = [500, 8, 100, 30];
let resized = oracle && process.platform === 'win32';
let interrupted = false, submitted = false, paste = false;
const deadline = setTimeout(() => { throw new Error('terminal readline deadline'); }, 4000);

function finish() {
  if (!resized || !interrupted || !submitted) return;
  clearTimeout(deadline);
  stdout.off('resize', resize);
  stdin.off('keypress', keypress);
  rl.close();
  rl.close();
  if (stdin.isRaw) throw new Error('Readline input still raw');
  if (!oracle && (stdin.listenerCount('data') || stdin.listenerCount('keypress')))
    throw new Error('Readline listeners remain');
  const probe = new Readable({read() {}});
  const defaults = createInterface(probe);
  if (String([defaults.escapeCodeTimeout, defaults.tabSize, defaults.crlfDelay, defaults.historySize]) !== String(byDefault))
    throw new Error('Readline defaults');
  defaults.close();
  stdout.write('readline:restored\n');
}

function resize() {
  if (stdout.columns !== 100 || stdout.rows !== 33) return;
  resized = true;
  stdout.write('tty:resized 100x33\n');
  finish();
}
function keypress(text, key) {
  if (key.name === 'paste') {
    if (text !== '中e\u0301🙂' || rl.cursor !== 9 || rl.line !== '中e\u0301Z中e\u0301🙂🙂')
      throw new Error('Bracketed paste ' + JSON.stringify([text, rl.cursor, rl.line]));
    paste = true;
  }
  if (key.name === 'c' && key.ctrl && text === '\x03') {
    if (!interrupted) throw new Error('Interface must handle SIGINT before external keypress');
    stdout.write('readline:raw-ctrl-c\n');
    finish();
  }
}
rl.on('SIGINT', () => { interrupted = true; });
rl.on('line', line => {
  if (line !== '中e\u0301Z中e\u0301🙂🙂' || (!oracle && !translatedPaste && !paste))
    throw new Error('Terminal line ' + JSON.stringify(line));
  submitted = true;
  stdout.write('readline:line=' + line + '\n');
});
stdout.on('resize', resize);
stdin.on('keypress', keypress);
rl.prompt();
stdout.write('\ntty:ready\n');
writeFileSync('node-input.ready', '');
if (!resized) writeFileSync('resize.ready', '');
