import EventEmitter from 'node:events';
const e = new EventEmitter(), log = [];
function first() {} function middle() {} function last() {}
e.on('x', first);e.on('x', middle);e.on('x', last);
e.on('removeListener', (name, listener) => {
  if (name !== 'x') return;
  log.push(listener === first ? 'first' : listener === middle ? 'middle' : 'last');
  if (listener === last) e.removeListener('x', first);
});
let refused = false;
try { e.removeAllListeners('x'); }
catch (error) {
  if (!(error instanceof TypeError) || error.code !== 'ERR_INVALID_ARG_TYPE') throw error;
  refused = true;
}
// Pinned Node itself rejects the next invalidated array slot in this case.
if (!refused || log.join(',') !== 'last,first' || e.listeners('x')[0] !== middle || e.listenerCount('x') !== 1) throw new Error('three-listener reentry contract');
e.removeAllListeners();
if (e.eventNames().length) throw new Error('three-listener cleanup contract');
