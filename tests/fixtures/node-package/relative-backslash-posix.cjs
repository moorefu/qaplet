const path = require('node:path');
const parentRelative = '..\\value.cjs';
const bare = '.\\value.cjs';
const paths = require.resolve.paths(parentRelative);
let loaded, resolved, failure;
try { loaded = require(parentRelative); resolved = require.resolve(parentRelative); } catch (error) { failure = error.code; }
const parentPaths = paths.length === 1 && paths[0] === __dirname;
const literalFile = loaded === 42 && resolved === path.join(__dirname, parentRelative);
if (!parentPaths || !literalFile) throw Error(`two-dot POSIX lookup paths: ${parentPaths}, literal file: ${literalFile}, ${failure}`);
if (require.resolve.paths(bare)[0] !== path.join(__dirname, 'node_modules')) throw Error('single-dot POSIX lookup paths');
try { require(bare); } catch (error) { if (error.code === 'MODULE_NOT_FOUND' || error.code === 'ERR_INVALID_MODULE_SPECIFIER') return; throw error; }
throw Error('single-dot POSIX backslash request must not load the neighboring file');
