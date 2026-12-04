import { isBuiltin } from 'node:module';
if (!isBuiltin('node:module')) throw new Error('provider first use');
// The C consumer configures a public 12 MiB engine heap. This ordinary 24 MiB
// text request exceeds it without crossing the separate Buffer/AB precheck.
try { 'x'.repeat(25165824); } catch {}
