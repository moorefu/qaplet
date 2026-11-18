import process from 'node:process';
import {homedir} from 'node:os';
const key = process.platform === 'win32' ? 'USERPROFILE' : 'HOME';
if (homedir() !== 'qaplet-host-home-07') throw new Error('controlled child home override');
delete process.env[key];
if (homedir() !== process.env.QAPLET_07_OS_HOME) throw new Error('actual OS profile fallback');
