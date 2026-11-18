let error;
try { require('./body-boundary.cjs'); } catch(value) { error=value; }
if(!(error instanceof SyntaxError) || globalThis.escapedFunctionBody!==undefined) throw new Error('exact CommonJS body boundary');
