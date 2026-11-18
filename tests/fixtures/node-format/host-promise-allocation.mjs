import {arm,after} from 'host:format-fault';
arm();
globalThis.pendingCandidates=[];
try { for (;;) pendingCandidates.push(Promise.reject(42)); } catch {}
after();
