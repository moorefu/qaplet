import { arm } from 'host:allocation';
arm();
try { await import('node:module'); } catch {}
