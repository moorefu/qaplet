import {URL} from 'node:url';import {unsafe} from 'host:path08';
try{globalThis.retainedURL=new URL('https://a/?q='+'x'.repeat(1024*1024));}catch(error){}
unsafe();
