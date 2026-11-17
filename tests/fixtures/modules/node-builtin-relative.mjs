import { file } from './crypto.mjs';
if (file !== 42) throw new Error('relative file must not be classified as builtin');
