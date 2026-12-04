let first, second;
for(let i=0;i<2;i++) { try {require('./cjs-retry-child.cjs');} catch(e) {if(i)second=e;else first=e;} }
if(first !== 'ordinary failure' || second !== first || globalThis.cjsFailures !== 2 || globalThis.cjsCacheRuns !== 1) throw Error('failure retry preserves dependency and side effects');
if(Object.values(require.cache).some(m => m && m.filename && /cjs-retry-child.cjs$/.test(m.filename))) throw Error('failed slot retained');
globalThis.cjsRepair = true;
if(require('./cjs-retry-child.cjs') !== 42 || globalThis.cjsFailures !== 3) throw Error('retry succeeds');
