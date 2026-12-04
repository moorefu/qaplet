import {check} from 'host:abort';
const a=new EventTarget(),b=new EventTarget();let rejectedRan=false;
const listener=()=>{}, rejected=()=>{rejectedRan=true};
const descriptor=Object.getOwnPropertyDescriptor(RangeError.prototype,'code');let intercepted=0;
Object.defineProperty(RangeError.prototype,'code',{configurable:true,set(){intercepted++}});
function limit(fn){let error;try{fn()}catch(value){error=value}if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT'||!Object.hasOwn(error,'code'))throw new Error('wrong limit channel or shape');}
try {
 a.addEventListener('x',listener);a.addEventListener('x',listener);check(1);
 a.addEventListener('y',listener);limit(()=>a.addEventListener('z',rejected));a.dispatchEvent(new Event('z'));check(2);
 b.addEventListener('x',listener);limit(()=>b.addEventListener('y',rejected));b.dispatchEvent(new Event('y'));check(3);
 if(rejectedRan || intercepted)throw new Error('rejected registration or poisoned error setter ran');
 a.removeEventListener('y',listener);b.addEventListener('y',listener);check(3);
 b.removeEventListener('x',listener);b.removeEventListener('y',listener);
 function inside(){}
 a.addEventListener('once',()=>{a.addEventListener('inside',inside);check(2)},{once:true});
 a.dispatchEvent(new Event('once'));check(2);
 a.removeEventListener('inside',inside);a.removeEventListener('x',listener);check(0);
} finally {if(descriptor)Object.defineProperty(RangeError.prototype,'code',descriptor);else delete RangeError.prototype.code;}
