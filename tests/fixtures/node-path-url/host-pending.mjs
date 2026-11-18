import {URL} from 'node:url';import {observe,unsafe} from 'host:path08';
globalThis.retainedURL=new URL('https://a/?q='+'x'.repeat(131072));globalThis.retainedParams=retainedURL.searchParams;observe();
await new Promise(()=>{});unsafe();
