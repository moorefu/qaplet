import * as exact from 'exact-fixture';
import * as same from 'exact-fixture/same';
import * as pattern from 'exact-fixture/pattern/check';

if (!exact.url.endsWith('?mode=*#literal*') || exact !== same) {
  throw Error('Exact exports must retain literal URL text and namespace identity');
}
if (!pattern.url.endsWith('?mode=check#patterncheck') || exact === pattern) {
  throw Error('Pattern exports must substitute the matched value and retain distinct identity');
}
