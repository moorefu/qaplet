import { arm } from 'host:allocation';
import { isBuiltin } from 'node:module';
if (!isBuiltin('module')) throw new Error('real provider first use');
arm();
try { new ArrayBuffer(2097152); } catch {}
