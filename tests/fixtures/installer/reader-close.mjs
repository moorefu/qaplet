// SPDX-License-Identifier: MIT
import {withReaders, diagnostic} from './readers.mjs';

function check(value) {
  if (!value) throw new Error('Lost operation or reader close failure');
}
const primary = Object.freeze(Object.assign(new Error('cancelled'), {code:'ABORT_ERR', entry:'file'}));
const sync = new Error('synchronous close');
const asyncError = new Error('async close');
for (const count of [1, 3]) {
  for (const failed of [true, false]) {
    for (const closeFailed of [true, false]) {
      const closed = [];
      const opened = [];
      let result, failure;
      try {
        result = await withReaders(opened, async () => {
          opened.push({close() { closed.push(1); if (closeFailed) throw sync; }});
          if (count === 3) {
            opened.push({async close() { closed.push(2); if (closeFailed) throw asyncError; }});
            opened.push({async close() { closed.push(3); }});
          }
          if (failed) throw primary;
          return 42;
        });
      } catch (error) { failure = error; }
      check(closed.join() === (count === 3 ? '1,2,3' : '1'));
      if (closeFailed) {
        check(failure.errors[0] === sync && (!failed || failure.cause === primary));
        if (count === 3) check(failure.errors[1] === asyncError);
        const report = diagnostic(failure);
        check(report.closeErrors.join() === (count === 3 ? 'synchronous close,async close' : sync.message));
        if (failed) check(report.reason === primary.message && report.code === primary.code &&
                          report.entry === primary.entry);
      } else check(failed ? failure === primary : result === 42);
    }
  }
}
// A failed open can contain close and fallback-close failures, while
// rollback carries {path,cause} reports and an independent reader may fail.
const opening = Object.assign(new Error('opening', {cause:new Error('close', {cause:new Error('fallback')})}),
  {code:'EIO', entry:'archive', cleanupError:new Error('cancel cleanup'),
   cleanupErrors:[{path:'stage', cause:new Error('rollback')}]});
let report;
try {
  await withReaders([{close() { throw sync; }}], () => { throw opening; });
} catch (error) { report = diagnostic(error); }
check(report.reason === 'opening' && report.code === 'EIO' && report.entry === 'archive');
check(report.causes.join() === 'close,fallback' && report.closeErrors.join() === sync.message);
check(report.cleanupErrors.join() === 'cancel cleanup,rollback' && !report.truncated);
const cyclic = new Error('cycle');
cyclic.cause = cyclic;
cyclic.entry = cyclic;
cyclic.cleanupError = 123n;
check(JSON.parse(JSON.stringify(diagnostic(cyclic))).truncated);
check(diagnostic({message:'x'.repeat(600), cleanupErrors:Array(40).fill({cause:cyclic})}).truncated);
// A transaction can own another reader scope. Both layers close after failure.
let nested;
try {
  await withReaders([{close() { throw sync; }}], () =>
    withReaders([{async close() { throw asyncError; }}], () => { throw primary; }));
} catch (error) { nested = error; }
const layers = diagnostic(nested);
check(layers.code === primary.code && layers.entry === primary.entry &&
      layers.reason === primary.message && !layers.truncated);
check(layers.closeErrors.join() === 'async close,synchronous close');
const cancelled = {close() { throw primary; }};
try {
  await withReaders([cancelled, {close() { throw sync; }}], () =>
    withReaders([cancelled], () => { throw primary; }));
} catch (error) { nested = error; }
const repeated = diagnostic(nested);
check(repeated.reason === 'cancelled' && repeated.code === 'ABORT_ERR' && !repeated.truncated);
check(repeated.closeErrors.join() === 'cancelled,cancelled,synchronous close');
nested.cause = nested;
check(diagnostic(nested).truncated);
check(diagnostic(10n ** 520n).truncated);
console.log('reader close ok');
