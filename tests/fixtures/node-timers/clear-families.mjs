import {setTimeout as sleep, setImmediate as waitImmediate} from 'node:timers/promises';

const seen = [];
clearTimeout(setImmediate(() => seen.push('timeout clear left immediate')));
clearInterval(setImmediate(() => seen.push('interval clear left immediate')));
clearImmediate(setTimeout(() => seen.push('immediate clear left timeout'), 1));
clearImmediate(setImmediate(() => { throw new Error('cleared immediate ran'); }));
clearTimeout(setInterval(() => { throw new Error('cleared interval ran'); }, 1));
clearInterval(setTimeout(() => { throw new Error('cleared timeout ran'); }, 1));

let repeats = 0;
await new Promise(resolve => {
  const watchdog = setTimeout(() => { throw new Error('interval did not recur'); }, 3000);
  const repeating = setInterval(function () {
    if (this !== repeating) throw new Error('interval receiver');
    if (++repeats === 3) {
      clearTimeout(repeating);
      clearTimeout(watchdog);
      resolve();
    }
  }, 1);
  clearImmediate(repeating);
});
await waitImmediate();
await sleep(10);
if (seen.sort().join() !== 'immediate clear left timeout,interval clear left immediate,timeout clear left immediate' ||
    repeats !== 3) throw new Error('clear families or interval recurrence');
