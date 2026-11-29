import process, {arch, pid, platform, release, version, versions} from 'node:process';
import os, {arch as osArch, endianness, platform as osPlatform, release as osRelease, type} from 'node:os';
import EventEmitter from 'node:events';
import {Readable, Writable} from 'node:stream';

function check(value, contract) {
  if (!value) throw new Error(contract);
}

check(process === globalThis.process && process instanceof EventEmitter, 'process identity');
check(Number.isInteger(pid) && pid > 0 && pid === process.pid, 'process pid');
check(platform === process.platform && arch === process.arch, 'process platform and arch');
check(version === process.version && versions === process.versions && release === process.release,
      'process version and release identity');
check(os.platform === osPlatform && os.arch === osArch && os.type === type &&
      os.release === osRelease && os.endianness === endianness, 'OS default and named identity');
check(osPlatform() === platform && osArch() === arch && type().length > 0 && osRelease().length > 0,
      'current OS facts');
check(['LE', 'BE'].includes(endianness()) && os.EOL === (platform === 'win32' ? '\r\n' : '\n'), 'OS byte conventions');
let receiver;
process.once('qaplet:identity', function () { receiver = this; });
check(process.emit('qaplet:identity') && receiver === process && !process.emit('qaplet:identity'), 'process event receiver');
check(typeof process.exit === 'function' && process.stdin instanceof Readable &&
      process.stdout instanceof Writable && process.stderr instanceof Writable, 'declared exit and stdio');
if (versions.qaplet) {
  check(release.name === 'qaplet' && version === 'v' + versions.qaplet &&
        typeof versions.quickjs === 'string', 'Qaplet identity');
  check(!('node' in versions) && !('v8' in versions) && !('modules' in versions), 'engine identity separation');
} else {
  check(release.name === 'node' && version === 'v' + versions.node, 'Node identity');
}
