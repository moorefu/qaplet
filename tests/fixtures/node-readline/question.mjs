import readline, {Interface, createInterface, promises} from 'node:readline';
import promiseReadline, {Interface as PromiseInterface, createInterface as createPromiseInterface}
  from 'readline/promises';
import {PassThrough, Writable} from 'node:stream';
import {writeFileSync} from 'node:fs';
import {createRequire, isBuiltin} from 'node:module';

const require = createRequire(import.meta.url);
const events = [];
let text = '';
const input = new PassThrough();
const output = new Writable({write(chunk, encoding, done) { text += chunk.toString(); done(); }});
const callback = createInterface({input, output, prompt: 'ready>'});
const promised = createPromiseInterface({input: new PassThrough(), output});
const errorInfo = error => [error.name, error.code, error.cause];
events.push(['identity', callback instanceof Interface, promised instanceof PromiseInterface,
  promised instanceof Interface, require('readline') === readline,
  require('node:readline/promises') === promises, promiseReadline === promises,
  isBuiltin('readline/promises')]);

callback.on('line', line => events.push(['line', line]));
callback.on('close', () => events.push(['close']));
callback.prompt();
callback.question('first?', line => events.push(['first', line, callback.getPrompt()]));
callback.question('second?', line => events.push(['second', line]));
callback.write('answer\nplain\n');
const callbackCancel = new AbortController();
callback.question('cancel?', {signal: callbackCancel.signal}, line => events.push(['cancel callback', line]));
callbackCancel.abort();
callback.write('after cancel\n');
callback.close();
callback.close();
try { callback.question('after close?', () => {}); }
catch (error) { events.push(['callback error', errorInfo(error)]); }

const first = promised.question('promise?');
let duplicateSettled = false;
promised.question('duplicate?').then(() => { duplicateSettled = true; }, () => { duplicateSettled = true; });
promised.write('yes\n');
events.push(['resolved', await first]);
const reason = new AbortController();
const canceled = promised.question('cancel promise?', {signal: reason.signal}).catch(errorInfo);
reason.abort('cause');
events.push(['aborted', await canceled]);
events.push(['preaborted', await promised.question('skip?', {signal: reason.signal}).catch(errorInfo)]);
events.push(['bad signal', await promised.question('invalid?', {signal: 1}).catch(errorInfo)]);
promised.close();
events.push(['closed question', await promised.question('closed?').catch(errorInfo)]);
events.push(['duplicate settled', duplicateSettled]);
writeFileSync('result.json', JSON.stringify([events, text]) + '\n');
