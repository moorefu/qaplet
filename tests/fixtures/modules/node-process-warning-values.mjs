import process from 'node:process';
let coerced=0;
const object={toString(){++coerced;throw new Error('warning coercion');}};
for(const value of [undefined,'a string',object]) {
  if(process.emit('warning',value)!==true) throw new Error('default printer missing');
}
if(coerced!==0) throw new Error('non-Error warning inspected');
process.emit('warning',new Error('qaplet07 warning values visible'));
