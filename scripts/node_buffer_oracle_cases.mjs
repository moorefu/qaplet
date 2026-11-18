// Test-only literal corpus generation with the locked original Node Oracle.
// The emitted fixture executes unchanged on Qaplet and the original Oracle.
const encodings=['utf8','utf-8','UTF8','utf16le','utf-16le','ucs2','ucs-2','ASCII','latin1','binary','hex','base64','base64url'];
const text=['','abc','éÿĀ','a\0😀','\ud800X\udc00','1a7','1ag123',' YW-J_\n?','a===','YWJj====junk','f','ab??cd','_-+/'];
const cases=[];
for(const encoding of encodings)for(const value of text){
  const writes=[];for(const capacity of [0,1,2,3,5,8]){const b=Buffer.alloc(10,0xaa);writes.push([capacity,b.write(value,1,capacity,encoding),b.toString('hex')]);}
  cases.push({encoding,value,hex:Buffer.from(value,encoding).toString('hex'),byteLength:Buffer.byteLength(value,encoding),writes});
}
const decodes=[];
for(const encoding of encodings)for(const bytes of [[],[0,65,128,255],[0xc0,0x80,0xe2,0x82],[0xed,0xa0,0x80],[0xf0,0x9f,0x98,0x80],[0xff,0xfe,0x3d,0xd8,0,0xde],[0x3d,0xd8,65]]){
  const b=Buffer.from(bytes);decodes.push({encoding,bytes,text:b.toString(encoding)});
}
process.stdout.write('// Generated only by the fixed original Node v24.21.0 using scripts/node_buffer_oracle_cases.mjs.\n');
process.stdout.write('const cases='+JSON.stringify(cases)+';\nconst decodes='+JSON.stringify(decodes)+';\n');
process.stdout.write(`
const assert=(ok,message)=>{if(!ok)throw new Error(message);};
for(const c of cases){
  assert(Buffer.from(c.value,c.encoding).toString('hex')===c.hex,'from '+c.encoding);
  assert(Buffer.byteLength(c.value,c.encoding)===c.byteLength,'byteLength '+c.encoding);
  for(const [capacity,count,hex] of c.writes){const b=Buffer.alloc(10,0xaa);assert(b.write(c.value,1,capacity,c.encoding)===count&&b.toString('hex')===hex,'write '+c.encoding+' '+capacity);}
}
for(const c of decodes)assert(Buffer.from(c.bytes).toString(c.encoding)===c.text,'decode '+c.encoding);
`);
