import path, { normalize, posix, win32 } from 'node:path';
function equal(actual, expected) { if (actual !== expected) throw new Error('path normalization: '+String(actual)); }
equal(normalize, path.normalize);
equal(posix, path.posix);
equal(win32, path.win32);
equal(posix.normalize('/a//b/../c/'), '/a/c/');
equal(win32.normalize('C:\\a\\..\\b\\'), 'C:\\b\\');
