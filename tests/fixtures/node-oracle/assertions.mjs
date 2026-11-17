// Identical raw fixture for the first public file-entry differential.
// Assertions expose results/errors/ordering through exit status before console exists.
const events = ['start'];
const result = [2, 3, 7].reduce((a, b) => a * b, 1);
let error;
try { throw new TypeError('fixture marker'); } catch (caught) { error = caught; }
events.push('finish');
if (result !== 42 || error.name !== 'TypeError' || 'code' in error ||
    events.indexOf('start') >= events.indexOf('finish')) {
  throw new Error('fixture assertion failed');
}
