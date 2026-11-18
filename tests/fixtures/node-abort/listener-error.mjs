const target=new EventTarget(), error=new TypeError('listener failure');let after=false,escaped=false;
error.code='ERR_EVENT_FIXTURE';target.addEventListener('work',()=>{throw error});target.addEventListener('work',()=>{after=true});
try{if(!target.dispatchEvent(new Event('work')))throw new Error('dispatch result')}catch{escaped=true}
if(escaped || !after || error.name!=='TypeError' || error.code!=='ERR_EVENT_FIXTURE')throw new Error('listener error channel');
