import { isBuiltin } from 'node:module';
if (!isBuiltin('node:module')) throw new Error('provider first use');
// The C consumer configures a public 1 MiB engine heap. This explicit 2 MiB
// backing request exceeds that limit independent of allocation layout.
try { new ArrayBuffer(2097152); } catch {}
