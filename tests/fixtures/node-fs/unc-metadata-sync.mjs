import { accessSync, lstatSync, realpathSync, statSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

writeFileSync('unc.txt', 'seed');
const drivePath = resolve('unc.txt');
const unc = `\\\\localhost\\${drivePath[0]}$${drivePath.slice(2)}`;
try {
  if (statSync(unc).size !== 4 || !lstatSync(unc).isFile()) throw new Error('UNC metadata');
  if (statSync(`${drivePath[0]}:unc.txt`).size !== 4) throw new Error('drive-relative metadata');
  accessSync(unc);
  if (realpathSync(unc).toLowerCase() !== unc.toLowerCase()) throw new Error('UNC canonical path');
} catch (error) {
  throw new Error(JSON.stringify({ code: error.code, syscall: error.syscall, path: error.path, message: error.message }));
}
