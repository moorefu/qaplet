import {appendFileSync} from 'node:fs';
process.on('exit', code => { appendFileSync('events.log', String(code)); process.exitCode = 0; throw Error('final hook'); });
await new Promise(() => {});
