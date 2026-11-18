import fs from 'node:fs';
import {arm} from 'host:faults';
arm(5);try{fs.openSync('qaplet-fs-26-native-allocation.tmp','w');}catch(e){}
throw new Error('actual native allocation refusal recovered');
