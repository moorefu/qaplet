import process from 'node:process';
import {arm} from 'host:process07';
const payload='selected environment admission';
arm();try {process.env.PAYLOAD=payload;}catch {}
try {process.env.AFTER='must refuse after the core failure';}catch {}
