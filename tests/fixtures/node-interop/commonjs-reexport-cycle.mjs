const first = await import('./cjs-reexports/cycle-a.cjs');
const second = await import('./cjs-reexports/cycle-b.cjs');
if (Object.keys(first).join(',') !== 'a,b,default,module.exports,tail' ||
    Object.keys(second).join(',') !== 'a,b,default,module.exports')
  throw new Error('CommonJS reexport cycle name order');
if (first.a !== 1 || first.b !== 2 || first.tail !== 3 || second.a !== 1 || second.b !== 2)
  throw new Error('CommonJS reexport cycle values');
