import {arm,after} from 'host:format-fault';
arm();
try { await import('./fault-target.mjs'); } catch {}
try { await import('./fault-target.mjs'); } catch {}
after();
