const target = new EventTarget();
const event = new Event('change', {cancelable:true});
const order = [];
function first(e) { order.push(this === target && e.target === target && e.currentTarget === target ? 'first' : 'bad'); e.preventDefault(); }
target.addEventListener('change', first);
target.addEventListener('change', first);
target.addEventListener('change', () => order.push('once'), {once:true});
if (target.dispatchEvent(event) !== false || event.defaultPrevented !== true) throw new Error('cancelation');
target.dispatchEvent(new Event('change'));
if (order.join(',') !== 'first,once,first' || event.target !== target || event.currentTarget !== null) throw new Error('dispatch order or identity');
