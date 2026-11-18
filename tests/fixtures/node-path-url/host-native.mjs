import path from 'node:path';import {pathToFileURL,fileURLToPath} from 'node:url';import {observe} from 'host:path08';
if(process.env.PAD.length!==524288)throw new Error('Copied native environment');
process.env.NATIVE_PADDING='x'.repeat(65536);
const cwd=process.cwd();if(path.resolve()!==cwd||fileURLToPath(pathToFileURL(cwd))!==cwd)throw new Error('Lazy current path view with tight native headroom');
if(path.posix.resolve('/a','b')!=='/a/b'||path.win32.resolve('C:\\a','b')!=='C:\\a\\b')throw new Error('Absolute paths need no environment snapshot');
observe();
