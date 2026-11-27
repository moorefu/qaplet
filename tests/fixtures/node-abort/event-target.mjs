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

// Omitted, null, and Boolean options have no internal property lookups.
let resistanceReads = 0;
let skipped = 0;
Object.defineProperty(Object.prototype, 'resistant', {
  configurable: true,
  get() { ++resistanceReads; return true; },
});
try {
  const propagation = new EventTarget();
  propagation.addEventListener('stop', event => event.stopImmediatePropagation());
  propagation.addEventListener('stop', () => ++skipped);
  propagation.addEventListener('stop', () => ++skipped, null);
  propagation.addEventListener('stop', () => ++skipped, false);
  propagation.addEventListener('stop', () => ++skipped, true);
  propagation.dispatchEvent(new Event('stop'));
} finally {
  delete Object.prototype.resistant;
}
if (resistanceReads || skipped) throw new Error('ordinary options inherited private propagation behavior');

const optionReads = [];
const optionTarget = new EventTarget();
optionTarget.addEventListener('fields', () => {}, new Proxy({}, {
  get(target, property, receiver) {
    optionReads.push(property);
    return Reflect.get(target, property, receiver);
  },
}));
const publicReads = optionReads.filter(name => typeof name === 'string');
if (publicReads.length !== 4 ||
    ['capture', 'once', 'passive', 'signal'].some(name => !publicReads.includes(name))) {
  throw new Error('ordinary options fields');
}
