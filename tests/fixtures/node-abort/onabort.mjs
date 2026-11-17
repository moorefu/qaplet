const controller=new AbortController(), signal=controller.signal, order=[];
signal.onabort=7;if(signal.onabort!==7)throw new Error('attribute getter value');
signal.onabort=null;
signal.addEventListener('abort',()=>order.push('listener'));
signal.onabort=()=>order.push('old');
signal.onabort=function(event){if(this!==signal||event.target!==signal||!event.isTrusted)throw new Error('attribute identity');order.push('attribute')};
controller.abort();
if(order.join(',')!=='attribute,listener')throw new Error('attribute registration order');
const cleared=new AbortController();let n=0;cleared.signal.onabort=()=>n++;cleared.signal.onabort=null;cleared.abort();if(n||cleared.signal.onabort!==null)throw new Error('cleared handler');
