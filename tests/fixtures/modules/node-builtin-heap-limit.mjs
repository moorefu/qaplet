import { isBuiltin } from 'node:module';
if (!isBuiltin('node:module')) throw new Error('provider first use');
// The C consumer configures a public 12 MiB engine heap. This explicit 24 MiB
// backing request exceeds that limit independent of allocation layout.
try { new ArrayBuffer(25165824); } catch {}
