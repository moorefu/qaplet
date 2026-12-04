import {createInterface} from 'node:readline';
import {PassThrough} from 'node:stream';
import {writeFileSync} from 'node:fs';

const observed = [];
const shape = rl => [rl.escapeCodeTimeout, rl.tabSize, rl.crlfDelay, rl.historySize, rl.history,
  rl.line, rl.cursor, rl.terminal, rl.getPrompt()];
const defaults = createInterface(new PassThrough());
observed.push(shape(defaults));
defaults.close();
const input = new PassThrough();
const rl = createInterface({input, terminal: false, tabSize: 2, escapeCodeTimeout: 50, crlfDelay: Infinity,
  historySize: 0, history: ['先'], removeHistoryDuplicates: true});
observed.push(shape(rl));
rl.on('line', line => observed.push(line));
rl.write('one\r');
rl.write(Buffer.from([10, 228, 184]));
rl.write(Buffer.from([173, 13, 10]));
rl.write('three\u2028four\u2029');
observed.push(rl.history);
rl.close();
for (const option of [{tabSize: 0}, {tabSize: '8'}, {escapeCodeTimeout: NaN}, {historySize: -1}, {history: false}]) {
  try {
    const invalid = createInterface({input: new PassThrough(), ...option});
    invalid.close();
    observed.push('unexpected option acceptance');
  } catch (error) { observed.push([error.name, error.code]); }
}
const aborted = new AbortController();
aborted.abort('already aborted');
const closing = createInterface({input: new PassThrough(), signal: aborted.signal});
closing.on('pause', () => observed.push('pause'));
await new Promise(resolve => closing.on('close', () => { observed.push('aborted closed'); resolve(); }));
writeFileSync('result.json', JSON.stringify(observed) + '\n');
