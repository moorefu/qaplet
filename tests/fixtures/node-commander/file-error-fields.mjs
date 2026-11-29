import { readFile, writeFile } from 'node:fs/promises';
import process from 'node:process';

const [operation, operand] = process.argv.slice(2);
if ((operation !== 'read' && operation !== 'write') || typeof operand !== 'string') {
  throw new TypeError('Expected a file operation and path');
}

let rejection;
try {
  if (operation === 'read') await readFile(operand, 'utf8');
  else await writeFile(operand, 'unexpected write\n', 'utf8');
} catch (error) {
  rejection = error;
}
if (!(rejection instanceof Error)) throw new Error('Expected a file Error rejection');

const fields = {};
const present = [];
for (const key of ['code', 'errno', 'syscall', 'path', 'dest']) {
  if (key in rejection) {
    present.push(key);
    fields[key] = rejection[key];
  }
}
process.stdout.write(JSON.stringify({
  errorClass: rejection.constructor.name,
  name: rejection.name,
  present,
  fields,
}) + '\n');
