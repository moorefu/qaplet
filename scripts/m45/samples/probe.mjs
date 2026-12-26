// SPDX-License-Identifier: MIT
import process from 'node:process';
import load from './load.cjs';

const samples = {
  'eventsource-parser'({createParser}) {
    const events = [];
    const parser = createParser({onEvent: e => events.push([e.id, e.event, e.data])});
    parser.feed('id: 2\r\nevent: tick\r\nda');
    parser.feed('ta: hello\r\ndata: world\r\n\r\n');
    return events;
  },
  'fast-string-width'({default: width}) {
    return [width('A中'), width('\x1b[32mOK\x1b[0m')];
  },
  'fast-wrap-ansi'({wrapAnsi}) {
    return wrapAnsi('red blue green', 8);
  },
  sisteransi({cursor, erase}) {
    return [cursor.up(2), erase.line];
  },
  asynckit({serial}) {
    return new Promise((resolve, reject) => {
      serial([3, 1, 2], (n, done) => done(null, n * 2),
        (error, values) => error ? reject(error) : resolve(values));
    });
  },
  'combined-stream'(CombinedStream) {
    return new Promise((resolve, reject) => {
      const stream = CombinedStream.create();
      const chunks = [];
      stream.append('first');
      stream.append(next => next('second'));
      stream.on('data', chunk => chunks.push(chunk));
      stream.on('error', reject);
      stream.on('end', () => resolve(chunks));
      stream.resume();
    });
  },
  'form-data'(FormData) {
    const form = new FormData();
    form.setBoundary('sample45');
    form.append('field', 'hello');
    return [form.getHeaders()['content-type'], form.getBuffer().toString('utf8')];
  },
  'proxy-from-env'({getProxyForUrl}) {
    process.env.HTTP_PROXY = 'http://127.0.0.1:8123';
    process.env.NO_PROXY = '127.0.0.1:8080';
    return [getProxyForUrl('http://127.0.0.1:8080/'), getProxyForUrl('http://127.0.0.1:8081/')];
  },
  accepts(accept) {
    const req = {headers: {accept: 'text/plain;q=0.2, application/json'}};
    return [accept(req).types('text', 'json'), accept(req).types('html')];
  },
  bytes(size) {
    return [size.parse('1.5kb'), size.format(1048576)];
  },
  'content-disposition'(disposition) {
    const header = disposition('docs/file name.txt');
    return [header, disposition.parse(header).parameters.filename];
  },
  'content-type'(type) {
    const parsed = type.parse('Text/Plain; Charset="utf-8"');
    return [parsed.type, parsed.parameters.charset, type.format(parsed)];
  },
  cookie(cookie) {
    return [cookie.parse('a=one%20two; a=3').a, cookie.serialize('a', 'x y', {httpOnly:true})];
  },
  encodeurl(encode) {
    return encode('/a b/%20/中');
  },
  'escape-html'(escape) {
    return escape('a <b> & "c"');
  },
  etag(tag) {
    return [tag('hello'), tag('hello', {weak:true})];
  },
  fresh(isFresh) {
    const response = {etag:'"v1"'};
    return ['W/"v1"', '"v2"'].map(value => isFresh({'if-none-match':value}, response));
  },
  'http-errors'(create) {
    const err = create(404, 'missing');
    return [err.status, err.message, err.expose, create(503).expose];
  },
  'iconv-lite'(codec) {
    const bytes = codec.encode('café', 'windows-1252');
    return [bytes.toString('hex'), codec.decode(bytes, 'windows-1252')];
  },
  'ipaddr.js'(ip) {
    return [ip.parse('127.0.0.1').range(), ip.parse('::1').kind(), ip.parse('10.1.2.3').match(ip.parseCIDR('10.0.0.0/8'))];
  },
  'mime-types'(mime) {
    return [mime.lookup('a.json'), mime.contentType('html'), mime.lookup('unknown.ext45')];
  },
  ms(ms) {
    return [ms('1.5h'), ms(120000, {long:true})];
  },
  'path-to-regexp'({match, compile}) {
    const path = compile('/item/:id')({id:'a b'});
    const parse = match('/item/:id');
    return [path, parse(path).params.id, parse('/item')];
  },
  'proxy-addr'(proxy) {
    const req = {socket:{remoteAddress:'127.0.0.1'}, headers:{'x-forwarded-for':'127.0.0.2'}};
    return [proxy(req, 'loopback'), proxy(req, () => false)];
  },
  qs(qs) {
    const values = qs.parse('filter[id]=1&tag=a&tag=b');
    return [values.filter.id, values.tag, qs.stringify(values, {arrayFormat:'repeat'})];
  },
  'range-parser'(parse) {
    const ranges = parse(10, 'bytes=0-2,-2');
    return [ranges.type, ranges.map(r => [r.start, r.end]), parse(10, 'bytes=11-')];
  },
  statuses(status) {
    return [status(418), status('No Content'), status.redirect[302]];
  },
  'type-is'(type) {
    return [type.is('application/problem+json', ['+json']), type.is('text/html', ['json'])];
  }
};

const [name, mode] = process.argv.slice(2);
let stage = 'load';
try {
  const api = mode === 'esm' ? await import(name) : load(name);
  stage = 'call';
  const value = await samples[name](api);
  console.log(JSON.stringify({name, value}));
} catch (e) {
  console.log(JSON.stringify({name, stage, error:String(e), code:e.code, stack:e.stack}));
}
