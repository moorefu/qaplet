import {URL} from 'node:url';import {collect} from 'host:path08';
new URL('https://a/?q=warm').searchParams.get('q');const baseline=collect();
for(let i=0;i<4;i++){
  globalThis.retainedURL=new URL('https://a/?q='+'x'.repeat(131072));globalThis.retainedParams=retainedURL.searchParams;
  const retained=collect();if(retained<=baseline+65536)throw new Error('Actual retained URL/params graph');
  retainedURL=null;
  if(retainedParams.get('q').length!==131072||collect()<=baseline+65536)throw new Error('Retained params own live associated URL state');
  globalThis.retainedIterator=retainedParams.entries();retainedParams=null;
  if(retainedIterator.next().value[1].length!==131072||collect()<=baseline+65536)throw new Error('Retained iterator owns params and associated URL state');
  retainedIterator=null;if(collect()>baseline+65536)throw new Error('Dropped URL/params cycles must be collectible');
}
