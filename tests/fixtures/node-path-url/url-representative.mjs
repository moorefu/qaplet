import {URL,URLSearchParams} from 'node:url';
// Assertion-only representative public surface; no console/process/Node shim.
let assertions=0;
function eq(actual,expected,label){assertions++;if(actual!==expected)throw Error(label+': '+JSON.stringify(actual)+' != '+JSON.stringify(expected));}
function bad(fn,label){assertions++;try{fn();}catch(e){if(e instanceof TypeError)return;throw e;}throw Error(label+': accepted');}
eq(new URL('HTTP://ExAmPlE.com:80/a/../b?x=1#z').href,'http://example.com/b?x=1#z','http');
eq(new URL('../d?q= a','https://example.test/a/b/c').href,'https://example.test/a/d?q=%20a','relative');
eq(new URL('mailto:me@example.test?subject=x').pathname,'me@example.test','opaque');
bad(()=>new URL('x','mailto:me@example.test'),'opaque-relative');
eq(new URL('file:///C|/a/../b').href,'file:///C:/b','file-drive');
eq(new URL('file://localhost/tmp/a').href,'file:///tmp/a','file-localhost');
eq(new URL('http://bücher.example/').hostname,'xn--bcher-kva.example','idna');
eq(new URL('http://e\u0301.example/').hostname,'xn--9ca.example','idna-nfc');
eq(new URL('http://faß.de/').hostname,'xn--fa-hia.de','idna-deviation');
bad(()=>new URL('http://a\u200db.test/'),'idna-joiner');
eq(new URL('http://0x7f.1/').hostname,'127.0.0.1','ipv4');
eq(new URL('http://[2001:0db8:0:0:0:0:0:1]/').hostname,'[2001:db8::1]','ipv6');
bad(()=>new URL('http://[2001:::1]/'),'ipv6-invalid');
bad(()=>new URL('http://example.test:65536/'),'port-invalid');
const u=new URL('https://a.test:444/a?x=1&x=2#z'), p=u.searchParams;
u.hostname='bücher.test';u.port='443';u.pathname='/a b';
eq(u.href,'https://xn--bcher-kva.test/a%20b?x=1&x=2#z','setters');
u.host='[bad';eq(u.hostname,'xn--bcher-kva.test','bad-setter-keeps-state');
p.append('a b','~');eq(u.search,'?x=1&x=2&a+b=%7E','live-serialize');
u.search='?z=3';eq(p,u.searchParams,'params-identity-search');eq(p.get('z'),'3','params-update');
u.href='http://b.test/?q=4';eq(p,u.searchParams,'params-identity-href');eq(p.get('q'),'4','href-update');
const s=new URLSearchParams('b=0&a=1&a=2&b=3');s.sort();eq(s.toString(),'a=1&a=2&b=0&b=3','stable-sort');
eq(new URLSearchParams('a=+&b=%FF&c=%EF%BB%BF&d=%').get('a'),' ','plus');
eq(new URLSearchParams('b=%FF').get('b'),'\uFFFD','malformed-utf8');
eq(new URLSearchParams('c=%EF%BB%BF').get('c'),'\uFEFF','bom');
eq(new URLSearchParams('d=%').get('d'),'%','malformed-percent');
eq(new URLSearchParams([['x','\uD800']]).toString(),'x=%EF%BF%BD','surrogate');
const d=new URLSearchParams('a=1&a=2&a=1');eq(d.has('a','2'),true,'has-value');d.delete('a','1');eq(d.toString(),'a=2','delete-value');eq(d.size,1,'size');
const live=new URLSearchParams('a=1&b=2&c=3'), seen=[];for(const [k,v] of live){seen.push(k+v);if(k==='a')live.delete('b');}eq(seen.join(','),'a1,c3','live-iteration');
const iter=new URLSearchParams([['x','1'],['y','2']]);eq([...iter.keys()].join(','),'x,y','keys');eq([...iter.values()].join(','),'1,2','values');let sum='';iter.forEach((v,k)=>sum+=k+v);eq(sum,'x1y2','forEach');
eq(new URL('http://x.test/?#').href,'http://x.test/?#','empty-query-hash');
eq(assertions,35,'assertion-count');
