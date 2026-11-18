const assert=(ok,message)=>{if(!ok)throw new Error(message);};
const e=new TextEncoder();assert(e.encoding==='utf-8' && e.encode('é😀\ud800').join(',')==='195,169,240,159,152,128,239,191,189','encode');
assert(e.encode({toString(){return 'A';},valueOf(){return 42;}}).join(',')==='65','encoder string conversion hint');
assert(new TextDecoder({toString(){return 'utf8';},valueOf(){return 'ascii';}}).encoding==='utf-8','decoder string conversion hint');
let out=new Uint8Array(5),r=e.encodeInto('é😀',out);assert(r.read===1&&r.written===2&&out.join(',')==='195,169,0,0,0','encodeInto no split');
const d=new TextDecoder();assert(d.encoding==='utf-8'&&!d.fatal&&!d.ignoreBOM,'decoder properties');
assert(d.decode(new Uint8Array([0xef,0xbb,0xbf,65]))==='A','strip BOM');
assert(new TextDecoder('utf8',{ignoreBOM:true}).decode(new Uint8Array([0xef,0xbb,0xbf,65]))==='\ufeffA','preserve BOM');
assert(d.decode(new Uint8Array([0xf0,0x9f]),{stream:true})===''&&d.decode(new Uint8Array([0x98,0x80]))==='😀','chunked UTF8');
assert(d.decode(new Uint8Array([0xe2,0x82]),{stream:true})===''&&d.decode()==='�','final truncation');
let error;try{new TextDecoder('utf8',{fatal:true}).decode(new Uint8Array([255]));}catch(e){error=e;}
assert(error instanceof TypeError&&error.code==='ERR_ENCODING_INVALID_ENCODED_DATA','fatal');
const fatalStream=new TextDecoder('utf8',{fatal:true});fatalStream.decode(new Uint8Array([0xf0]),{stream:true});
try{fatalStream.decode(new Uint8Array([255]),{stream:true});}catch(e){error=e;}
assert(error.code==='ERR_ENCODING_INVALID_ENCODED_DATA'&&fatalStream.decode(new Uint8Array([65]))==='A','fatal stream resets');
const u=new TextDecoder('utf-16le');
assert(u.decode(new Uint8Array([0xff,0xfe,0x3d]),{stream:true})===''&&u.decode(new Uint8Array([0xd8,0,0xde]))==='😀','chunked UTF16');
assert(u.decode(new Uint8Array([0,0xd8,65,0]))==='�A','invalid UTF16');
assert(u.decode(new Uint8Array([65]))==='�','odd UTF16');
