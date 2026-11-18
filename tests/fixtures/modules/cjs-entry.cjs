function check(value, message) { if (!value) throw new Error(message); }
check(arguments.length === 5, 'five wrapper arguments');
check(this === exports && exports === module.exports, 'initial exports receiver');
check(module.id === '.' && module.parent === null && !module.loaded, 'root metadata');
check(require.main === module && require !== module.require, 'main and module require');
check(Object.getPrototypeOf(require.cache) === null, 'ordinary cache');
check(require.cache[__filename] === module, 'cached before body');
check(module.filename === __filename && module.path === __dirname, 'native filename metadata');
