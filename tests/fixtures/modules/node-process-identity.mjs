import process, {pid, platform, arch, version, versions, release} from 'node:process';
import os, {platform as osPlatform, arch as osArch, type, release as osRelease, endianness, EOL} from 'node:os';
import EventEmitter from 'node:events';
function check(value) { if (!value) throw new Error('process identity'); }
check(process === globalThis.process && process instanceof EventEmitter);
check(pid === process.pid && Number.isInteger(pid) && pid > 0);
check(platform === process.platform && arch === process.arch);
check(version === process.version && versions === process.versions && release === process.release);
check(os.platform === osPlatform && os.arch === osArch && os.type === type && os.release === osRelease && os.endianness === endianness);
check(osPlatform() === platform && osArch() === arch && typeof type() === 'string' && osRelease().length > 0);
check(['LE','BE'].includes(endianness()) && EOL === (platform === 'win32' ? '\r\n' : '\n'));
let receiver;
process.once('qaplet:identity', function() { receiver = this; });
check(process.emit('qaplet:identity') && receiver === process && !process.emit('qaplet:identity'));
if (versions.qaplet) {
  check(release.name === 'qaplet' && version === 'v' + versions.qaplet && typeof versions.quickjs === 'string');
  check(!('node' in versions) && !('v8' in versions) && !('modules' in versions));
  for (const future of ['exit','nextTick','stdin','stdout','stderr']) check(!(future in process));
}
