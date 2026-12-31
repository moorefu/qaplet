// SPDX-License-Identifier: MIT
import { mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { fault } from './journal-faults.mjs';
import { writeAtomicSync } from './journal-probe.mjs';

mkdirSync('journal');
const write = text => writeAtomicSync('journal', 'note', text);
function check(ok) { if (!ok) throw Error('Journal write contract'); }
function fail(fields, expected) {
  Object.assign(fault, {write:null, close:null, cleanup:null}, fields);
  let caught;
  try { write('new'); }
  catch (error) { caught = error; }
  check(caught && readFileSync('journal/note', 'utf8') === expected);
  check(readdirSync('journal').join() === 'note');
  return caught;
}

write('old');
const full = Error('disk full'), close = Error('close'), cleanup = Error('cleanup');
check(fail({write:full}, 'old') === full);
check(fail({close}, 'old') === close);
for (const fields of [{write:full, close}, {write:full, cleanup}]) {
  const error = fail(fields, 'old');
  check(error instanceof AggregateError && error.cause === full &&
        error.errors[0] === full && error.errors[1] === (fields.close ?? cleanup));
}
const late = fail({cleanup}, 'new');
check(late.published && late.code === 'ERR_AFTER_REPLACE' && late.cause === cleanup);
console.log('journal ok');
