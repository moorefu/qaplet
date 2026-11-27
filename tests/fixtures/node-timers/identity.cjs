const t = require('node:timers');
for (const name of ['setTimeout','clearTimeout','setInterval','clearInterval','setImmediate','clearImmediate']) {
  if (t[name] !== globalThis[name]) throw new Error('timer identity: '+name);
}
let count = 0;
const object = {};
const h = setTimeout(function(a,b) {
  if (this !== h || a !== object || b !== 17 || ++count !== 1) throw new Error('timeout receiver/arguments');
}, 1, object, 17);
if (h.ref() !== h || h.unref() !== h || h.hasRef() !== false || h.ref() !== h || !h.hasRef()) throw new Error('reference contract');
const gone = setImmediate(() => { throw new Error('cleared immediate'); });
clearImmediate(gone); clearImmediate(gone);
setTimeout(() => { if(count !== 1) throw new Error('timeout absent'); }, 15);
