import { URL as ModuleURL, URLSearchParams as ModuleParams } from 'node:url';
const eq=(a,b)=>{if(a!==b)throw new Error('URL construction assertion');};
eq(ModuleURL,URL);eq(ModuleParams,URLSearchParams);
eq(new URL('https://例え.テスト:443/a/../b?x=1#h').href,'https://xn--r8jz45g.xn--zckzah/b?x=1#h');
eq(new URL('../x','https://a/b/c').href,'https://a/x');
eq(new URL('http://0x7f.1/').hostname,'127.0.0.1');
eq(new URL('https://[2001:0db8::1]:443/').host,'[2001:db8::1]');
eq(new URL('constructor:foo').href,'constructor:foo');
eq(new URL('https://😀:😀@example.com').username,'%F0%9F%98%80');
const u=new URL('https://a/?a=1');eq(u.searchParams,u.searchParams);u.searchParams.append('q','~ ');eq(u.href,'https://a/?a=1&q=%7E+');

// Run boundaries must preserve code points, existing escapes and parser delimiters.
const prefix='x'.repeat(1023);
const segment=prefix+"é😀 %2f'!";
const encoded=prefix+"%C3%A9%F0%9F%98%80%20%2f'!";
const file=new URL('./'+segment+'\\tail?x=1#mark','file:///root/entry');
eq(file.href,'file:///root/'+encoded+'/tail?x=1#mark');
const custom=new URL('custom://host/'+segment+'\\tail?x=1#mark');
eq(custom.href,'custom://host/'+encoded+'\\tail?x=1#mark');
file.pathname='/'+segment+'?#tail';
eq(file.href,'file:///'+encoded+'%3F%23tail?x=1#mark');
eq(new URL('/'+prefix+'%2e/../tail','file:///root/entry').pathname,'/tail');
