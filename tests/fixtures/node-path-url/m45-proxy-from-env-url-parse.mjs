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

for (const path of ['/a:b', 'dir/a:b', './a:b', '/a:b/c:d']) {
  const parsed = parse(path + '?q=1');
  if (parsed.protocol !== null || parsed.host !== null || parsed.pathname !== path ||
      parsed.path !== path + '?q=1' || parsed.query !== 'q=1') {
    throw new Error('relative path colon mistaken for scheme');
  }
}

const emptyQuery = parse('http://x?');
if (emptyQuery.search !== '?' || emptyQuery.query !== '' ||
    emptyQuery.pathname !== '/' || emptyQuery.path !== '/?') {
  throw new Error('legacy URL parse empty query fields differ');
}

const emptyHash = parse('http://x#');
if (emptyHash.hash !== '#' || emptyHash.pathname !== '/' || emptyHash.path !== '/') {
  throw new Error('legacy URL parse empty hash fields differ');
}

const protocolRelative = parse('//host/path', false, true);
if (protocolRelative.protocol !== null || protocolRelative.slashes !== true ||
    protocolRelative.host !== 'host' || protocolRelative.pathname !== '/path' ||
    protocolRelative.href !== '//host/path') {
  throw new Error('legacy URL parse protocol-relative fields differ');
}

const opaque = parse('mailto:user@example.com');
if (opaque.protocol !== 'mailto:' || opaque.auth !== 'user' ||
    opaque.host !== 'example.com' || opaque.hostname !== 'example.com' ||
    opaque.pathname !== null) {
  throw new Error('legacy URL parse opaque fields differ');
}

const emptyPassword = parse('http://:pass@x/a');
if (emptyPassword.auth !== ':pass' || emptyPassword.host !== 'x' ||
    emptyPassword.pathname !== '/a') {
  throw new Error('legacy URL parse empty username fields differ');
}

const opaqueHost = parse('foo:bar');
if (opaqueHost.protocol !== 'foo:' || opaqueHost.host !== 'bar' ||
    opaqueHost.hostname !== 'bar' || opaqueHost.pathname !== null) {
  throw new Error('legacy URL parse opaque host fields differ');
}
