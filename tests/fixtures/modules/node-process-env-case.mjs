import {env,platform} from 'node:process';
const upper='QAPLET_07_Ö', lower='qaplet_07_ö';
env[upper]='first';env[lower]='second';
if (platform === 'win32') {
  if (env[upper] !== 'second' || !Object.keys(env).includes(upper) || Object.keys(env).includes(lower)) throw new Error('Windows Unicode environment case');
  delete env[lower];if (env[upper] !== undefined) throw new Error('Windows Unicode environment deletion');
} else {
  if (env[upper] !== 'first' || env[lower] !== 'second') throw new Error('POSIX environment case');
}
delete env[upper];delete env[lower];
