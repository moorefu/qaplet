globalThis.held = [];
try { for (let i=0;i<100000;i++) held.push(Buffer.alloc(8)); }
catch (error) { /* Actual SDK metadata refusal remains permanently latched. */ }
