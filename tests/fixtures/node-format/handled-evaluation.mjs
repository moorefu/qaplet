let first,second;
try { await import('./support-evaluation.mjs'); } catch(error) { first=error; }
try { await import('./support-evaluation.mjs'); } catch(error) { second=error; }
if(first!==globalThis.evaluationError || second!==first || globalThis.failedEvaluations!==1) throw new Error('handled sticky evaluation');
