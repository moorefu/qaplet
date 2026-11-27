import exact from 'encoded/a%20b';
import wildcard from 'encoded/files/a%20b';
if (exact !== 42 || wildcard !== 43) throw Error('encoded package subpath');

let caught;
try { await import('encoded/files/a%2fb'); } catch (error) { caught = error; }
if (!(caught instanceof TypeError) || caught.code !== 'ERR_INVALID_MODULE_SPECIFIER') {
  throw Error('encoded separator still rejected');
}
