/* SPDX-License-Identifier: MIT */
import {createInterface, emitKeypressEvents} from 'node:readline';
import {createInterface as createPrompt} from 'node:readline/promises';
import {PassThrough, Writable} from 'node:stream';
import {observe} from 'host:readline';

const failure = (operation, code = 'ERR_QAPLET_LIMIT') => {
  let raised;
  try { operation(); } catch (error) { raised = error; }
  if (raised?.code !== code || (code === 'ERR_QAPLET_LIMIT' && !(raised instanceof RangeError)))
    throw new Error('Expected ' + code + ': ' + raised);
};
const check = (condition, label) => { if (!condition) throw new Error(label); };
const send = (input, text) => new Promise((resolve, reject) =>
  input.write(Buffer.from(text), error => error ? reject(error) : resolve()));
const terminal = (options = {}) => {
  const input = new PassThrough();
  const rl = createInterface({input, terminal: true, escapeCodeTimeout: 50, ...options});
  return {input, rl};
};
const names = ['data', 'keypress', 'end', 'close', 'newListener', 'removeListener', 'error'];
const listeners = input => names.map(name => input.listenerCount(name)).join(',');
const detached = (input) => check(listeners(input) === '0,0,0,0,0,0,0', 'input listeners after cleanup: ' + listeners(input));
const limitEvent = rl => new Promise(resolve => rl.once('error', error => resolve([error.name, error.code])));
const flush = () => new Promise(resolve => setImmediate(resolve));

observe(0);
{
  const {input, rl} = terminal({historySize: Infinity});
  observe(1);
  const lines = [];
  rl.on('line', value => lines.push(value));
  rl.write('中');
  rl.write('a');
  rl.pause();
  failure(() => rl.write('\n12345'));
  check(rl.paused && rl.line === '中a' && rl.cursor === 2 && !lines.length, 'atomic terminal write');
  rl.write(null, {ctrl: true, name: 'u'});
  rl.write('ab\n');
  rl.write('cd\n');
  rl.write('e');
  failure(() => rl.write(null, {name: 'return'}));
  check(String(rl.history) === 'cd,ab' && String(lines) === 'ab,cd' && rl.line === 'e', 'history count limit');
  rl.removeAllListeners('line');
  rl.close();
  rl.close();
  detached(input);
}
{
  const {input, rl} = terminal({historySize: 2, history: ['中', 'a'], removeHistoryDuplicates: true});
  rl.write('ab');
  failure(() => rl.write(null, {name: 'return'}));
  check(String(rl.history) === '中,a' && rl.line === 'ab', 'history byte limit');
  rl.write(null, {ctrl: true, name: 'u'});
  rl.write('b\n');
  check(String(rl.history) === 'b,中', 'history logical count eviction');
  rl.write(null, {name: 'up'});
  check(rl.line === 'b', 'history previous');
  rl.write(null, {name: 'down'});
  check(rl.line === '', 'history next');
  rl.close();
  detached(input);
}
{
  const {input, rl} = terminal({historySize: 0});
  const lines = [];
  rl.on('line', value => lines.push(value));
  await send(input, '\x1b[200~ab\nc');
  check(!lines.length && rl.line === '', 'paste stays private until its end');
  await send(input, 'd\x1b[201~');
  check(String(lines) === 'ab' && rl.line === 'cd' && !rl.history.length, 'exact paste budget');
  const error = limitEvent(rl);
  await send(input, '\x1b[200~abc\ndef');
  check(String(await error) === 'RangeError,ERR_QAPLET_LIMIT' && rl.closed &&
    String(lines) === 'ab' && rl.line === 'cd', 'paste overflow does not deliver its prefix');
  rl.removeAllListeners('line');
  detached(input);
}
{
  const {input, rl} = terminal();
  const keys = [];
  input.on('keypress', (_, key) => keys.push(key.name));
  await send(input, '\x1b[1234');
  await new Promise(resolve => setTimeout(resolve, 100));
  check(String(keys) === 'undefined' && !rl.closed, 'unfinished escape timeout');
  const error = limitEvent(rl);
  await send(input, '\x1b[12345');
  check(String(await error) === 'RangeError,ERR_QAPLET_LIMIT' && rl.closed &&
    String(keys) === 'undefined', 'unfinished escape budget');
  input.removeAllListeners('keypress');
  detached(input);
}
for (const [bytes, code] of [['\x1b[1', 'ERR_QAPLET_INCOMPLETE_ESCAPE'],
                            ['\x1b[200~ab', 'ERR_QAPLET_INCOMPLETE_PASTE']]) {
  const {input, rl} = terminal();
  const streamError = limitEvent(rl);
  input.end(Buffer.from(bytes));
  check(String(await streamError) === 'Error,' + code && rl.closed, 'incomplete sequence EOF');
  detached(input);
}
{
  const {input, rl} = terminal();
  const events = [];
  rl.on('line', text => events.push(text));
  const closed = new Promise(resolve => rl.once('close', resolve));
  input.end(Buffer.from('tail'));
  await closed;
  check(String(events) === 'tail', 'ordinary EOF preserves terminal tail');
  rl.removeAllListeners('line');
  detached(input);
}
{
  const input = new PassThrough();
  const rl = createPrompt({input, terminal: true});
  const question = rl.question('answer');
  const result = question.catch(error => [error.name, error.code]);
  await send(input, '\x03');
  check(String(await result) === 'AbortError,ABORT_ERR' && rl.closed, 'Ctrl+C cancellation');
  detached(input);
}
{
  const input = new PassThrough();
  const rl = createPrompt({input, terminal: true});
  const question = rl.question('answer');
  await send(input, 'ok\r');
  check(await question === 'ok', 'terminal question answer');
  const result = rl.question('second').catch(error => error.code);
  await send(input, '\x04');
  check(await result === 'ERR_USE_AFTER_CLOSE' && rl.closed, 'Ctrl+D separate from cancellation');
  detached(input);
}
{
  const input = new PassThrough();
  input.setMaxListeners(0);
  const onData = () => {};
  for (let i = 0; i < 15; i++) input.on('error', onData);
  failure(() => createInterface({input, terminal: true}));
  check(input.listenerCount('error') === 15 && !input.listenerCount('data') &&
    !input.listenerCount('keypress'), 'constructor listener rollback');
  input.removeAllListeners('error');
  detached(input);
}
{
  const input = new PassThrough();
  emitKeypressEvents(input);
  const closed = new Promise(resolve => input.once('close', resolve));
  input.destroy();
  await closed;
  detached(input);
}
{
  const input = new PassThrough();
  emitKeypressEvents(input, {escapeCodeTimeout: 50});
  const keypress = new Promise(resolve => input.once('keypress', (_, key) => resolve(key.name)));
  await send(input, '\x1b');
  check(await keypress === 'escape' && input.isPaused(), 'standalone keypress-owned flow retired');
  check(!input.listenerCount('data'), 'inactive parser released its data subscription');
  input.destroy();
  await flush();
  detached(input);
}
{
  const input = new PassThrough();
  input.setMaxListeners(0);
  emitKeypressEvents(input);
  const existing = () => {};
  const usage = input.eventNames().reduce((count, name) => count + input.listenerCount(name), 0);
  const reserved = 15 - usage;
  for (let index = 0; index < reserved; index++) input.on('existing', existing);
  failure(() => input.on('keypress', () => {}));
  check(input.listenerCount('existing') === reserved && !input.listenerCount('keypress') &&
    !input.listenerCount('data') && input.readableFlowing === null, 'atomic keypress admission');
  input.removeListener('existing', existing);
  const keypress = new Promise(resolve => input.once('keypress', (_, key) => resolve(key.name)));
  await send(input, 'x');
  check(await keypress === 'x' && input.listenerCount('existing') === reserved - 1,
    'keypress retry preserves existing listeners');
  input.removeAllListeners('existing');
  input.destroy();
  await flush();
  detached(input);
}
{
  const input = new PassThrough();
  const keys = [];
  const listener = text => keys.push(text);
  emitKeypressEvents(input);
  input.on('keypress', listener);
  await send(input, 'a');
  input.removeListener('keypress', listener);
  check(!input.listenerCount('data') && input.isPaused(), 'idle keypress registration');
  input.resume();
  await send(input, 'gap');
  input.on('keypress', listener);
  await send(input, 'b');
  check(String(keys) === 'a,b', 'keypress registration survives an idle interval');
  input.removeListener('keypress', listener);
  input.end();
  await flush();
  detached(input);
}
{
  const input = new PassThrough();
  const refusal = new Error('refused outer data attachment');
  const keys = [];
  let nested = false;
  const onKey = value => keys.push(value);
  const onNew = name => {
    if (name === 'data' && !nested) {
      nested = true;
      input.on('keypress', onKey);
      throw refusal;
    }
  };
  emitKeypressEvents(input);
  input.on('newListener', onNew);
  let raised;
  try { input.on('keypress', () => {}); } catch (error) { raised = error; }
  check(raised === refusal && input.listenerCount('keypress') === 1 &&
    input.listenerCount('data') === 1, 'nested keypress admission survived the outer refusal');
  await send(input, 'x');
  check(String(keys) === 'x', 'nested listener receives input from its parser');
  input.removeListener('newListener', onNew);
  input.removeListener('keypress', onKey);
  input.destroy();
  await flush();
  detached(input);
}
{
  let hold = false, release;
  const output = new Writable({write(_bytes, _encoding, done) {
    if (hold) release = done;
    else done();
  }});
  const {input, rl} = terminal({output, historySize: 0});
  rl.write('a');
  await flush();
  hold = true;
  output.write(Buffer.alloc(1024 * 1024));
  rl.pause();
  failure(() => rl.write('b'));
  check(rl.line === 'a' && rl.cursor === 1 && rl.paused, 'redraw rejection leaves the editor unchanged');
  failure(() => rl.write('b\nc'));
  check(rl.line === 'a' && rl.cursor === 1 && rl.paused, 'batch redraw rejection leaves the editor unchanged');
  hold = false;
  release();
  await flush();
  rl.write('b');
  check(rl.line === 'ab' && rl.cursor === 2 && !rl.paused, 'redraw retry');
  rl.close();
  detached(input);
  output.end();
}
{
  const {input, rl} = terminal({historySize: 0});
  let submitted;
  rl.once('line', text => { submitted = text; });
  rl.line = '中a';
  rl.cursor = 2;
  failure(() => { rl.line = '中ab'; });
  check(rl.line === '中a' && rl.cursor === 2, 'assigned UTF-8 line bound');
  rl.write(null, {name: 'return'});
  check(submitted === '中a', 'submission of the admitted assignment');
  let nested;
  rl.once('line', () => {
    try { rl.write('1234'); } catch (error) { nested = error; }
  });
  rl.write('a\nb');
  check(nested instanceof RangeError && nested.code === 'ERR_QAPLET_LIMIT' &&
    rl.line === 'b' && rl.cursor === 1, 'reentrant write sees the accepted outer tail');
  rl.close();
  detached(input);
}
observe(2);
observe(3);
observe(4);
