import EventEmitter from 'node:events';
function check(value) { if (!value) throw new Error('remove-all reentry contract'); }
for (const action of ['remove', 'add', 'remove-add']) {
  const e = new EventEmitter(), log = [];
  function first() {} function second() {} function late() {}
  e.on('value', first);e.on('value', second);
  e.on('removeListener', (event, listener) => {
    if (event !== 'value') return;
    log.push(listener === first ? 'first' : listener === second ? 'second' : 'late');
    if (listener === second) {
      if (action !== 'add') e.removeListener('value', first);
      if (action !== 'remove') e.on('value', late);
    }
  });
  check(e.removeAllListeners('value') === e);
  check(log.join(',') === 'second,first');
  check(e.listenerCount('value') === (action === 'remove' ? 0 : 1));
  if (action !== 'remove') check(e.listeners('value')[0] === late);
  e.removeAllListeners();check(e.eventNames().length === 0);
}
{
  const e = new EventEmitter(), log = [];
  function first() {} function second() {} function late() {}
  e.on('value', first);e.on('value', second);
  e.on('removeListener', (event, listener) => {
    if (event !== 'value') return;
    log.push(listener === second ? 'second' : 'first');
    if (listener === second) { e.removeListener('value', first);e.on('new-event', late); }
  });
  e.removeAllListeners();
  check(log.join(',') === 'second,first' && e.eventNames().length === 0);
}
