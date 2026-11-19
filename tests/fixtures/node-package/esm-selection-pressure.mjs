import {createRequire} from 'node:module';
import fs from 'node:fs';
import {act} from 'host:package';
const require = createRequire(import.meta.url);
const first = await import('one');
if (first.value !== 42 || require('./retire.cjs').value !== 42) throw Error('initial selection');
const key = require.resolve('./retire.cjs');
act('held');
require.cache[key].parent.children = [];
delete require.cache[key];
createRequire(import.meta.url);
act('released');
fs.writeFileSync(new URL('./node_modules/one/a', import.meta.url), 'export const value=99;');
let refusal;
try { await import('two'); } catch (error) { refusal = error; }
if (!(refusal instanceof RangeError) || refusal.code !== 'ERR_QAPLET_LIMIT') throw Error('selection budget');
act('quota');
const again = await import('one');
if (first !== again || again.value !== 42) throw Error('bounded ESM selection changed');
act('observe');
if (act('mode') === 'esm-selection-held') { await new Promise(() => {}); act('unsafe'); }
