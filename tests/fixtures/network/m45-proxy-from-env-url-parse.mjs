import { parse } from 'node:url';

const absolute = parse('http://127.0.0.1:8123/path?q=1#fragment');
if (absolute.protocol !== 'http:' || absolute.host !== '127.0.0.1:8123' ||
    absolute.hostname !== '127.0.0.1' || absolute.port !== '8123' ||
    absolute.pathname !== '/path' || absolute.search !== '?q=1' ||
    absolute.query !== 'q=1' || absolute.path !== '/path?q=1') {
  throw new Error('legacy URL parse absolute fields differ');
}

const relative = parse('/path?q=1');
if (relative.pathname !== '/path' || relative.query !== 'q=1' ||
    relative.path !== '/path?q=1') throw new Error('legacy URL parse relative fields differ');
