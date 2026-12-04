// Generate literals only with the fixed original Node v24.21.0 and its three
// locked flags. The emitted assertion-only file runs unchanged on both hosts.
const category=process.argv[2];
const prelude=String.raw`
import {Buffer} from 'node:buffer';
const rows=[];
const shape=v=>typeof v==='bigint'?{bigint:String(v)}:typeof v==='number'&&(!Number.isFinite(v)||Object.is(v,-0))?{number:Object.is(v,-0)?'-0':String(v)}:v;
function record(label,fn){try{rows.push([label,'ok',fn()]);}catch(e){rows.push([label,'error',e.name,e.code??null]);}}
`;
const bodies={
coercion:String.raw`
for(const method of ['writeUInt8','writeUInt32LE','writeUIntLE','writeIntBE','writeBigUInt64LE','writeDoubleLE'])for(const effect of ['mutate','detach','throw']){
  record(method+':value:'+effect,()=>{
    const b=Buffer.alloc(8),raw=b.buffer,trace=[];let result;
    try{result=b[method]({valueOf(){trace.push('value');if(effect==='throw')throw new SyntaxError('sentinel');if(effect==='detach')raw.transfer(0);else b.fill(7);return method.includes('Big')?1n:1;}},0,6);}
    catch(e){result=[e.name,e.code??null];}
    return [trace,result,b.length,raw.byteLength,b.toString('hex')];
  });
}
for(const method of ['readUIntLE','writeUIntLE'])record(method+':length-object-order',()=>{
  const trace=[],b=Buffer.alloc(8);let result;
  try{result=method.startsWith('read')?b[method]({valueOf(){trace.push('offset');return 0;}},{valueOf(){trace.push('length');return 2;}}):b[method]({valueOf(){trace.push('value');return 1;}},{valueOf(){trace.push('offset');return 0;}},{valueOf(){trace.push('length');return 2;}});}
  catch(e){result=[e.name,e.code??null];}return [trace,result,b.toString('hex')];
});
for(const method of ['writeBigUInt64LE','writeBigInt64BE'])record(method+':changing-BigInt-value',()=>{
  const b=Buffer.alloc(8),trace=[],values=[0n,0n,0x12345678n,0x100000000n];let i=0;
  const result=b[method]({valueOf(){trace.push('value:'+i);return values[i++];}});return [trace,result,b.toString('hex')];
});
`,
receivers:String.raw`
const suffixes=['UInt8','Int8','UInt16LE','UInt16BE','Int16LE','Int16BE','UInt32LE','UInt32BE','Int32LE','Int32BE','UIntLE','UIntBE','IntLE','IntBE','BigUInt64LE','BigUInt64BE','BigInt64LE','BigInt64BE','FloatLE','FloatBE','DoubleLE','DoubleBE'];
for(const suffix of suffixes)for(const kind of ['buffer','u8','u16','object','proxy','null'])for(const operation of ['read','write']){
  record(operation+suffix+':receiver:'+kind,()=>{
    const trace=[],values=[128,255,127,63,1,2,3,4],object={...values,length:8};
    let b=kind==='buffer'?Buffer.from(values):kind==='u8'?new Uint8Array(values):kind==='u16'?new Uint16Array(values):kind==='null'?null:object;
    if(kind==='proxy')b=new Proxy(object,{get(t,p){trace.push('get:'+String(p));return t[p];},set(t,p,v){trace.push('set:'+String(p)+':'+String(v));t[p]=v;return true;}});
    const result=operation==='read'?Buffer.prototype[operation+suffix].call(b,0,6):Buffer.prototype[operation+suffix].call(b,suffix.startsWith('Big')?1n:1.5,0,6);
    return [shape(result),trace,kind==='null'?null:Array.from({length:8},(_,i)=>shape(b[i]))];
  });
}
`,
integers:String.raw`
for(const signed of [false,true])for(const little of [true,false])for(const count of [1,2,3,4,5,6]){
  const bits=count*8,kind=signed?'Int':'UInt',endian=little?'LE':'BE';
  const methods=['read'+kind+endian,'write'+kind+endian];
  if([1,2,4].includes(count))methods.push('read'+kind+(count===1?'8':bits+endian),'write'+kind+(count===1?'8':bits+endian));
  for(let pair=0;pair<methods.length;pair+=2){const [read,write]=methods.slice(pair,pair+2),variable=pair===0;
    const lo=signed?-(2**(bits-1)):0,hi=2**(bits-(signed?1:0))-1;
    for(const value of [lo,hi,lo+1,hi-1,0,-0,1.5,-1.5,NaN,undefined,null,'2',lo-1,hi+1,Infinity,-Infinity]){
      record(write+':'+count+':'+typeof value+':'+String(value),()=>{const b=Buffer.alloc(10,0xaa);const result=variable?b[write](value,1,count):b[write](value,1);return [result,b.toString('hex'),shape(variable?b[read](1,count):b[read](1))];});
    }
    for(const hex of ['ffffffffffff','800000000000','000000000080','123456789abc'])record(read+':'+count+':'+hex,()=>shape(variable?Buffer.from(hex,'hex')[read](0,count):Buffer.from(hex,'hex')[read](0)));
  }
}
`,
bigint:String.raw`
for(const signed of [false,true])for(const endian of ['LE','BE']){
  const read='readBig'+(signed?'Int':'UInt')+'64'+endian,write='writeBig'+(signed?'Int':'UInt')+'64'+endian;
  for(const value of [0n,1n,-1n,-(2n**63n),2n**63n-1n,2n**63n,2n**64n-1n,2n**64n,-(2n**63n)-1n,undefined,null,0,1,NaN,Infinity,-Infinity,'1','18446744073709551616',true,Symbol('v')]){
    record(write+':'+typeof value+':'+String(value),()=>{const b=Buffer.alloc(10,0xaa);return [b[write](value,1),b.toString('hex'),shape(b[read](1))];});
  }
  for(const hex of ['ffffffffffffffff','0000000000000080','8000000000000000','123456789abcdef0'])record(read+':'+hex,()=>shape(Buffer.from(hex,'hex')[read]()));
  for(const primitive of [1n,1,'1',2n**64n])record(write+':object:'+typeof primitive+':'+String(primitive),()=>{const trace=[],b=Buffer.alloc(8);let result;try{result=b[write]({valueOf(){trace.push('value');return primitive;}});}catch(e){result=[e.name,e.code??null];}return [trace,result,b.toString('hex')];});
}
`,
floats:String.raw`
for(const kind of ['Float','Double'])for(const endian of ['LE','BE']){
  const read='read'+kind+endian,write='write'+kind+endian;
  for(const value of [0,-0,1,-1,Math.PI,1.1,1+2**-24,1+3*2**-24,2**-149,2**-150,3*2**-150,2**-126,2**-126-2**-149,2**-1074,2**-1022,Number.MAX_VALUE,3.4028234663852886e38,3.4028235677973366e38,NaN,Infinity,-Infinity,undefined,null,'1.25',1n,Symbol('value')]){
    record(write+':'+typeof value+':'+String(value),()=>{const b=Buffer.alloc(12,0xaa);return [b[write](value,1),b.toString('hex'),shape(b[read](1))];});
    record(write+':indexed:'+typeof value+':'+String(value),()=>{const b={...Array(12).fill(0xaa),length:12};return [Buffer.prototype[write].call(b,value,1),Array.from({length:12},(_,i)=>b[i]),shape(Buffer.prototype[read].call(b,1))];});
  }
  for(const hex of ['0000000000000000','0000008000000000','0000807f00000000','000080ff00000000','0100807f00000000','0000c07f00000000','010000000000f07f','000000000000f8ff','0100000000000000','ffffffffffffffff']){
    record(read+':'+hex,()=>shape(Buffer.from(hex,'hex')[read]()));
    record(read+':indexed:'+hex,()=>{const b={...Buffer.from(hex,'hex'),length:8};return shape(Buffer.prototype[read].call(b));});
  }
}
`,
errors:String.raw`
const fixed=['UInt8','Int8','UInt16LE','UInt16BE','Int16LE','Int16BE','UInt32LE','UInt32BE','Int32LE','Int32BE','BigUInt64LE','BigUInt64BE','BigInt64LE','BigInt64BE','FloatLE','FloatBE','DoubleLE','DoubleBE'];
for(const suffix of fixed)for(const operation of ['read','write'])for(const offset of [undefined,null,0,-0,0.5,-1,8,7,NaN,Infinity,-Infinity,'0',true,0n,Symbol('offset'),{}])for(const length of [0,1,4,8]){
  const method=operation+suffix;
  record(method+':'+length+':'+typeof offset+':'+String(offset),()=>{const b=Buffer.alloc(length);return shape(operation==='read'?b[method](offset):b[method](suffix.startsWith('Big')?1n:1,offset));});
}
for(const suffix of ['UIntLE','UIntBE','IntLE','IntBE'])for(const operation of ['read','write'])for(const length of [undefined,null,0,1,3,6,7,-1,1.5,'2',NaN,Infinity,1n,Symbol('size'),{}])for(const offset of [undefined,null,0,0.5,-1,'0',{}]){
  const method=operation+suffix;
  record(method+':'+typeof length+':'+String(length)+':'+typeof offset+':'+String(offset),()=>{const b=Buffer.alloc(8);return shape(operation==='read'?b[method](offset,length):b[method](1,offset,length));});
}
for(const suffix of fixed)for(const value of [Infinity,1n,Symbol('value')])for(const offset of [null,-1,0]){
  const method='write'+suffix;
  record(method+':precedence:'+typeof value+':'+String(value)+':'+String(offset),()=>Buffer.alloc(0)[method](value,offset));
}
for(const method of ['writeUInt8','writeUInt32LE','writeUIntLE','writeIntBE','writeBigUInt64LE','writeDoubleLE']){
  record(method+':coercion-order',()=>{const trace=[],b=Buffer.alloc(8);let result;try{result=b[method]({valueOf(){trace.push('value');return method.includes('Big')?1n:1;}},{valueOf(){trace.push('offset');return 0;}},{valueOf(){trace.push('size');return 2;}});}catch(e){result=[e.name,e.code??null];}return [trace,result,b.toString('hex')];});
}
`,
};
if(!bodies[category])throw new Error('numeric category required');
const body=prelude+bodies[category];
const run=new Function(body.replace("import {Buffer} from 'node:buffer';",'')+'\nreturn rows;');
const expected=run();
process.stdout.write('// Generated by scripts/node_buffer_numeric_cases.mjs using fixed original Node v24.21.0.\n'+body+'\nconst expected='+JSON.stringify(expected)+';\n');
process.stdout.write(`
if(rows.length!==expected.length)throw new Error('numeric observation count');
for(let i=0;i<rows.length;i++)if(JSON.stringify(rows[i])!==JSON.stringify(expected[i]))throw new Error('numeric '+i+' '+JSON.stringify(rows[i])+' expected '+JSON.stringify(expected[i]));
`);
