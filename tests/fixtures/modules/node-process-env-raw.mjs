import {env,platform} from 'node:process';
if(platform === 'win32' && env.QAPLET_07_RAW_PATH !== 'C:\\qaplet-07\\raw path') throw new Error('raw Windows environment value');
