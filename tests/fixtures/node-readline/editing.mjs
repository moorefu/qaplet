/* SPDX-License-Identifier: MIT */
import readline, {createInterface, Interface, clearLine, emitKeypressEvents, moveCursor} from 'node:readline';
import {EventEmitter} from 'node:events';
import {PassThrough, Writable} from 'node:stream';
import {writeFileSync} from 'node:fs';

process.env.TERM = 'xterm-256color';
const input = new PassThrough();
const rl = createInterface({input, terminal: true, prompt: '', tabSize: 2, escapeCodeTimeout: 50});
const observed = [];
const point = () => [rl.line, rl.cursor];
const feed = (chunks) => new Promise(resolve => {
  input.once('keypress', (text, key) => {
    observed.push([text ?? null, key.name, key.ctrl, ...point()]);
    resolve();
  });
  for (const chunk of chunks) input.write(Buffer.from(chunk));
});

rl.prompt();
rl.write('中🙂');
observed.push(point());
await feed([[27], '[D']);
await feed(['e']);
await feed([[0xcc], [0x81]]);
rl.write(null, {ctrl: true, name: 'h'});
observed.push(point());
await feed([[27], '[F']);
rl.on('SIGINT', () => observed.push('interface SIGINT'));
await feed([[3]]);
rl.removeAllListeners('SIGINT');
await feed([[3]]);
rl.close();
rl.close();

const bytes = [];
const stream = new Writable({write(chunk, encoding, done) { bytes.push(chunk.toString()); done(); }});
await new Promise(resolve => moveCursor(stream, -2, 1, resolve));
await new Promise(resolve => clearLine(stream, 0, resolve));
await new Promise(resolve => moveCursor(undefined, 0, 0, resolve));

const standalone = new PassThrough();
emitKeypressEvents(standalone, {escapeCodeTimeout: 50});
emitKeypressEvents(standalone);
const escape = new Promise(resolve => standalone.once('keypress', (text, key) => resolve([text ?? null, key.name])));
standalone.write(Buffer.from([27]));
observed.push(await escape);
standalone.resume();
standalone.write('ignored');
await new Promise(resolve => setImmediate(resolve));
const rearmed = new Promise(resolve => standalone.once('keypress', text => resolve(text)));
standalone.write('b');
observed.push(await rearmed);
standalone.end();

const emitted = [
  rl instanceof Interface, rl instanceof EventEmitter, readline.Interface === Interface,
  rl.terminal, rl.tabSize, rl.escapeCodeTimeout, observed, bytes
];
const expected = [
  true, true, true, true, 2, 50,
  [['中🙂', 3], [null, 'left', false, '中🙂', 1], ['e', 'e', false, '中e🙂', 2],
    ['\u0301', undefined, false, '中e\u0301🙂', 3], ['中e🙂', 2], [null, 'end', false, '中e🙂', 4],
    'interface SIGINT', ['\u0003', 'c', true, '中e🙂', 4], ['\u0003', 'c', true, '中e🙂', 4],
    [null, 'escape'], 'b'], ['\x1b[2D\x1b[1B', '\x1b[2K']
];
if (JSON.stringify(emitted) !== JSON.stringify(expected)) throw new Error(JSON.stringify(emitted));
writeFileSync('result.json', JSON.stringify(emitted));
