const query='q'.repeat(50000);
const first=await import('./support-identity.mjs?'+query+'#one');
const same=await import('./support-identity.mjs?'+query+'#one');
const second=await import('./support-identity.mjs?'+query+'#two');
if(first!==same || first.ordinal!==1 || second.ordinal!==2 || !first.meta.url.endsWith(query+'#one')) throw new Error('URL query is not a native path');
