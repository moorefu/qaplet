import fs from 'node:fs';if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
import {rejected} from './assert.mjs';await rejected(()=>import('./search/file'),'ERR_MODULE_NOT_FOUND');await rejected(()=>import('./search/dir'),'ERR_UNSUPPORTED_DIR_IMPORT');
