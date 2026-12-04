// SPDX-License-Identifier: MIT
// Developer generation only. The SDK embeds the checked derived JS bytes.
'use strict';
const fs=require('fs'),crypto=require('crypto');
if(process.version!=='v24.21.0')throw Error('Use the fixed original Node generator');
const parserSource=process.binding('natives')['internal/deps/acorn/acorn/dist/acorn'];
if(crypto.createHash('sha256').update(parserSource).digest('hex')!=='8d2da0e1fe4258b4b990ef3f4691c2ab67fc19a92c37f933e1600e97d8ec20e1')throw Error('Pinned generator parser drift');
const parser={exports:{}};Function('exports','module',parserSource)(parser.exports,parser);
const source=fs.readFileSync(process.argv[2],'utf8');
const ast=parser.exports.parse(source,{ecmaVersion:2025,sourceType:'script'});
const counts={calls:0,reads:0,arrays:0,objects:0,forOf:0,spread:0,regex:0,views:0};
const children=n=>Object.values(n).flatMap(v=>Array.isArray(v)?v.filter(x=>x&&typeof x.type==='string'):v&&typeof v.type==='string'?[v]:[]).sort((a,b)=>a.start-b.start);
function original(n,overrides=new Map()) {
  let s='',at=n.start;
  for(const c of children(n)){if(c.start<at)continue;s+=source.slice(at,c.start)+(overrides.get(c)??render(c));at=c.end;}
  return s+source.slice(at,n.end);
}
function target(n) {
  if(n.type!=='MemberExpression')return original(n);
  return render(n.object)+(n.computed?'['+render(n.property)+']':'.'+source.slice(n.property.start,n.property.end));
}
function key(n){return n.computed?render(n.property):JSON.stringify(n.property.name);}
function render(n) {
  if(n.type==='BinaryExpression' && n.operator==='instanceof' && n.right.type==='Identifier' && n.right.name==='Array')return 'arrayIsArray('+render(n.left)+')';
  if(n.type==='CallExpression' && n.callee.type==='MemberExpression') {
    counts.calls++;const m=n.callee;
    return '_qMember('+render(m.object)+','+key(m)+','+!!m.optional+')'+(n.optional||m.optional?'?.':'')+'('+n.arguments.map(render).join(',')+')';
  }
  if(n.type==='MemberExpression'){counts.reads++;return '_qGet('+render(n.object)+','+key(n)+','+!!n.optional+')';}
  if(n.type==='AssignmentExpression')return target(n.left)+' '+n.operator+' '+render(n.right);
  if(n.type==='UpdateExpression')return n.prefix?n.operator+target(n.argument):target(n.argument)+n.operator;
  if(n.type==='UnaryExpression' && n.operator==='delete')return 'delete '+target(n.argument);
  if(n.type==='ArrayExpression'){counts.arrays++;return '_qArray('+original(n)+')';}
  if(n.type==='ObjectExpression'){counts.objects++;return '_qObject('+original(n)+')';}
  if(n.type==='Literal' && n.regex){counts.regex++;return '_qRegex('+source.slice(n.start,n.end)+')';}
  if(n.type==='ForOfStatement'){counts.forOf++;return original(n,new Map([[n.right,'_qIterable('+render(n.right)+')']]));}
  if(n.type==='SpreadElement'){counts.spread++;return '..._qIterable('+render(n.argument)+')';}
  if(n.type==='NewExpression') {
    const text='new ('+render(n.callee)+')('+n.arguments.map(render).join(',')+')';
    if(n.callee.type==='Identifier' && n.callee.name==='Uint8Array'){counts.views++;return '_qView('+text+')';}
    if(n.callee.type==='Identifier' && n.callee.name==='RegExp')return '_qRegex('+text+')';
    if(n.callee.type==='Identifier' && n.callee.name==='Array')return '_qArray('+text+')';
    return text;
  }
  // Method/property keys and binding patterns are syntax, not reads.
  if(n.type==='Property')return source.slice(n.start,n.key.end)+(n.shorthand?'':source.slice(n.key.end,n.value.start)+render(n.value))+source.slice(n.value.end,n.end);
  if(n.type==='MethodDefinition')return source.slice(n.start,n.value.start)+render(n.value);
  return original(n);
}
const result=render(ast);
parser.exports.parse(result,{ecmaVersion:2025,sourceType:'script'});
fs.writeFileSync(process.argv[3],result);
fs.writeFileSync(process.argv[3]+'.transform.json',JSON.stringify({parser_sha256:'8d2da0e1fe4258b4b990ef3f4691c2ab67fc19a92c37f933e1600e97d8ec20e1',counts,input_sha256:crypto.createHash('sha256').update(source).digest('hex'),output_sha256:crypto.createHash('sha256').update(result).digest('hex')},null,2)+'\n');
