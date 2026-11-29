import { lstatSync, realpathSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// The host creates target/ and a real symbolic link or Windows junction.
const link = pathToFileURL(resolve('link'));
if (!lstatSync(link).isSymbolicLink()) throw new Error('link metadata should report a symbolic link');
if (!statSync(link).isDirectory()) throw new Error('stat should follow the link');
if (realpathSync(link) !== resolve('target')) throw new Error('realpath should resolve the target');
