import fs from 'node:fs';
import {arm,CALLOC_REFUSAL} from 'host:faults';
arm(CALLOC_REFUSAL);try{fs.openSync('qaplet-fs-26-native-allocation.tmp','w');}catch(e){}
throw new Error('actual native allocation refusal recovered');
