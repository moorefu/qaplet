import { parse, format } from 'node:url';

const limit = 32 * 1024;
for (const size of [0, 1, limit - 1, limit]) parse('x'.repeat(size));

function expectsLimit(input, label) {
  let error;
  try { parse(input); } catch (caught) { error = caught; }
  if (!error || error.code !== 'ERR_QAPLET_LIMIT')
    throw new Error('missing URL budget rejection for ' + label);
}

expectsLimit('x'.repeat(limit + 1), 'total');
expectsLimit('x?' + 'a'.repeat(limit), 'query');
expectsLimit('x#' + 'a'.repeat(limit), 'fragment');
expectsLimit('https://' + 'a'.repeat(limit) + '@example.org/', 'auth');
expectsLimit('\u00e9'.repeat(limit / 2) + 'x', 'UTF-8 length');

if (format({pathname: 'x'.repeat(limit)}).length !== limit) throw Error('exact formatting budget');
for (const value of [{pathname: 'x'.repeat(limit), hash: 'tail'},
    {pathname: '?'.repeat(limit / 2)}, {auth: ' '.repeat(limit), hostname: 'x'}]) {
  let error;
  try { format(value); } catch (cause) { error = cause; }
  if (error?.code !== 'ERR_QAPLET_LIMIT') throw Error('URL formatting budget exceeded');
}
