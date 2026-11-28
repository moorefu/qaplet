import fs, { accessSync, existsSync, mkdirSync, renameSync, unlinkSync, constants } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

const directory = 'qaplet-mutation';
const source = `${directory}/old.txt`;
const destination = `${directory}/new.txt`;
equal(mkdirSync(directory, 0o700), undefined);
fs.writeFileSync(source, 'seed');
equal(accessSync(source, constants.F_OK), undefined);
equal(accessSync(source, constants.R_OK), undefined);
equal(existsSync(source), true);
equal(renameSync(pathToFileURL(resolve(source)), destination), undefined);
equal(fs.readFileSync(destination, 'utf8'), 'seed');
equal(existsSync(source), false);
let failure;
try { renameSync(source, destination); } catch (error) { failure = error; }
equal(failure?.constructor, Error);
equal(failure.code, 'ENOENT');
equal(failure.syscall, 'rename');
equal(failure.path, process.platform === 'win32' ? resolve(source) : source);
equal(failure.dest, process.platform === 'win32' ? resolve(destination) : destination);
equal(unlinkSync(destination), undefined);
equal(existsSync(destination), false);
