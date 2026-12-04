if(Buffer.concat([],2).length!==0)throw new Error('empty concat length');
const empty = Buffer.alloc(0);
const first = Buffer.from([1, 2]);
const last = Buffer.from([3]);
if (Buffer.concat([empty, first, empty, last, empty]).join(',') !== '1,2,3')
  throw new Error('empty chunks must not interrupt concat');
if (Buffer.concat([first, empty, last], 4).join(',') !== '1,2,3,0')
  throw new Error('explicit concat length must pad only after all copied chunks');
if (Buffer.concat([empty, first, new Uint8Array(0), last], 2).join(',') !== '1,2')
  throw new Error('explicit concat length must cap the copy');
let invalid;
try { Buffer.concat([first, null], 1); } catch (error) { invalid = error; }
if (!(invalid instanceof TypeError) || invalid.code !== 'ERR_INVALID_ARG_TYPE')
  throw new Error('concat must validate an input after the output is full');
