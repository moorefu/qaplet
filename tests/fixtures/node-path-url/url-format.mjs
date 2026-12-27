/* SPDX-License-Identifier: MIT */
import url, {URL, format} from 'node:url';
const eq = (value, expected) => {
  if (value !== expected) throw Error('URL format mismatch ' + value + ' != ' + expected);
};
eq(url.format, format);
eq(format.name, 'urlFormat');
eq(format.length, 2);
eq(format(new URL('https://x:y@example.com/a?b=2#c')), 'https://x:y@example.com/a?b=2#c');
eq(format({protocol: 'http:', hostname: '127.0.0.1', port: 8090, pathname: '/x', search: '?q=1'}),
  'http://127.0.0.1:8090/x?q=1');
eq(format({protocol: 'https', hostname: '::1', port: '8080', auth: 'a:b@c',
  pathname: 'doc?#', search: 'a#b#c', hash: 'index'}), 'https://a:b%40c@[::1]:8080/doc%3F%23?a%23b%23c#index');
eq(format({protocol: 'http', host: 'x:89', hostname: 'y', port: 90, path: '/ignored'}), 'http://x:89');
eq(format({slashes: true, hostname: '[::1]', pathname: 'x'}), '//[::1]/x');
eq(format({hostname: 'example.org', protocol: 'mailto:', auth: 'user'}), 'mailto:user@example.org');
eq(format({protocol: 'file:', pathname: '/doc'}), 'file:///doc');
eq(format({protocol: 'ws:', hostname: 'x', pathname: 'a', search: '?', hash: '#'}), 'ws://x/a?#');
eq(format({pathname: 'a#b?c', search: 'a#b#c', hash: 'end'}), 'a%23b%3Fc?a%23b%23c#end');
for (const value of [null, 42, false]) {
  let problem;
  try { format(value); } catch (error) { problem = error; }
  eq(problem?.code, 'ERR_INVALID_ARG_TYPE');
}
