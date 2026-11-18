globalThis.held = Buffer.alloc(8 * 1024 * 1024);
try { Buffer.alloc(8 * 1024 * 1024); } catch (error) { /* Real refusal remains permanent. */ }
