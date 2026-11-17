// Controlled runner probe; both endpoints here are the fixed Oracle, never Qaplet.
import {writeFileSync} from 'node:fs';
const variant = process.argv[2] || 'normal';
const error = new TypeError('message deliberately not compared');
error.code = 'ERR_FIXTURE';
const output = {result: variant === 'result' ? 43 : 42,
  error: {name: error.name, code: error.code},
  events: variant === 'order' ? ['finish', 'start', 'independent'] :
    variant === 'race' ? ['independent', 'start', 'finish'] : ['start', 'independent', 'finish'],
  cwd: process.cwd(), pid: process.pid, elapsed: 5, race: variant === 'race' ? 'right' : 'left'};
if (variant === 'missing-error-field') delete output.error.code;
if (variant === 'range') output.elapsed = 999;
writeFileSync('effect.bin', variant === 'file' ? 'changed\0尾' : 'same\0尾');
console.log(JSON.stringify(output));
