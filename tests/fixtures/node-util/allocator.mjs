import {format} from 'node:util';
import {arm, forbidden} from 'host:allocation';

const value = 'x'.repeat(400 * 1024);
arm();
try { format('%s!', value); }
catch {}
forbidden();
