import object, * as namespace from './commonjs-nul.cjs';
import { writeFileSync } from 'node:fs';

const name = 'edge\u0000suffix';
const hasSlot = Object.hasOwn(namespace, name);
const slotValue = namespace[name];
if (!Object.hasOwn(object, name) || object[name] !== 42 || namespace.edge !== 17)
  throw new Error('the default property and separate prefix export must survive');
if (slotValue !== (hasSlot ? 42 : undefined))
  throw new Error('the ESM namespace must agree with its own export slots');
const observation = { hasSlot, slotValue: slotValue ?? null, defaultValue: object[name], prefix: namespace.edge };
writeFileSync('observation.json', JSON.stringify(observation));
