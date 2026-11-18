import EventEmitter from 'node:events';
function check(value) { if (!value) throw new Error('once removal notification identity'); }
for (const multiple of [false, true]) {
  for (const operation of ['original', 'wrapper', 'all', 'emit']) {
    const e = new EventEmitter(), notices = [], calls = [];
    function first() { calls.push('first'); }
    function once() { calls.push('once'); }
    if (multiple) e.on('x', first);
    e.once('x', once);
    const wrapper = e.rawListeners('x')[multiple ? 1 : 0];
    check(wrapper !== once);
    e.on('removeListener', (event, listener) => {
      if (event === 'x') notices.push(listener);
    });
    if (operation === 'original') e.removeListener('x', once);
    else if (operation === 'wrapper') e.removeListener('x', wrapper);
    else if (operation === 'all') e.removeAllListeners('x');
    else e.emit('x');
    const expected = multiple && operation !== 'original' ? wrapper : once;
    check(notices[0] === expected);
    check(notices.length === (multiple && operation === 'all' ? 2 : 1));
    if (multiple && operation === 'all') check(notices[1] === first);
    check(calls.join(',') === (operation === 'emit' ? multiple ? 'first,once' : 'once' : ''));
    check(e.listenerCount('x') === (multiple && operation !== 'all' ? 1 : 0));
    e.removeAllListeners();check(e.eventNames().length === 0);
  }
}
{
  const e = new EventEmitter(), notices = [];
  function first() {} function second() {}
  e.once('x', first);e.once('x', second);
  const wrappers = e.rawListeners('x');
  e.on('removeListener', (event, listener) => { if (event === 'x') notices.push(listener); });
  e.removeAllListeners('x');
  check(notices.length === 2 && notices[0] === wrappers[1] && notices[1] === first);
  e.removeAllListeners();check(e.eventNames().length === 0);
}
