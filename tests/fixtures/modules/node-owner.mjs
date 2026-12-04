import { check } from 'host:node-owner';
check();
await Promise.resolve().then(() => check()).then(() => check());
