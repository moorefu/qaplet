import {check,stop} from 'host:backing';
const held=Buffer.alloc(8);check();
held.writeDoubleLE({valueOf(){stop();return 1;}});
throw new Error('numeric conversion continued after stop');
