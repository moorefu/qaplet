import {createInterface} from 'node:readline/promises';
import {observe} from 'host:readline';

const controller = new AbortController();
const rl = createInterface({input: process.stdin});
const forbidden = () => observe(9);
rl.on('line', forbidden);
rl.on('close', forbidden);
rl.question('held?', {signal: controller.signal}).then(forbidden, forbidden);
observe(1);
