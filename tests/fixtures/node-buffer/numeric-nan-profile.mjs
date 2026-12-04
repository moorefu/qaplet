// Known engine representation difference, explicitly outside parity fixtures.
// Observed on Linux/Windows x86_64: the selected QuickJS NaN-boxing normalizes
// Number NaN payload/sign; numeric writes emit positive quiet NaN. Original
// Node retains these Number NaN bits. Other architectures remain unrun.
const oracle=typeof process==='object'&&typeof process.versions?.node==='string';
const cases=[
  ['FloatLE','0100c07f','0100c07f','0000c07f'],
  ['FloatLE','0100c0ff','0100c0ff','0000c07f'],
  ['FloatBE','7fc00001','7fc00001','7fc00000'],
  ['FloatBE','ffc00001','ffc00001','7fc00000'],
  ['DoubleLE','010000000000f87f','010000000000f87f','000000000000f87f'],
  ['DoubleLE','010000000000f8ff','010000000000f8ff','000000000000f87f'],
  ['DoubleBE','7ff8000000000001','7ff8000000000001','7ff8000000000000'],
  ['DoubleBE','fff8000000000001','fff8000000000001','7ff8000000000000'],
];
for(const [suffix,input,node,qaplet] of cases){
  const source=Buffer.from(input,'hex'),value=source['read'+suffix]();
  if(!Number.isNaN(value))throw new Error('NaN read '+suffix);
  const out=Buffer.alloc(source.length);out['write'+suffix](value);
  if(out.toString('hex')!==(oracle?node:qaplet))throw new Error('known NaN profile '+suffix+' '+input);
}
