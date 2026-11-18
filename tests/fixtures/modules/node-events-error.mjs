import EventEmitter from 'node:events';
const e = new EventEmitter();
function check(v) { if (!v) throw new Error('error event contract'); }
const error = new TypeError('identity');
try { e.emit('error', error); throw new Error('not thrown'); } catch (caught) { check(caught === error); }
for (const value of [42, undefined]) {
  try { e.emit('error', value); throw new Error('not thrown'); }
  catch (caught) { check(caught instanceof Error && caught.code === 'ERR_UNHANDLED_ERROR' && caught.context === value); }
}
const inherited = Object.create(Error.prototype);
try { e.emit('error', inherited);throw new Error('not thrown'); }
catch (caught) { check(caught === inherited); }
let calls = 0;
e.on('error', function(value) { ++calls;check(this === e && value === error); });
check(e.emit('error', error) && calls === 1);
e.on('error', () => { throw error; });
try { e.emit('error', error); throw new Error('swallowed'); } catch (caught) { check(caught === error); }
e.removeAllListeners('error');
check(!e.emit('ordinary'));
