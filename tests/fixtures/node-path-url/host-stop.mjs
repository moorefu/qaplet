import {URL} from 'node:url';import {stop,unsafe} from 'host:path08';
new URL({toString(){stop();return 'https://a/';}},{toString(){unsafe();return 'https://b/';}});unsafe();
