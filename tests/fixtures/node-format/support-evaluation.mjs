globalThis.failedEvaluations=(globalThis.failedEvaluations || 0)+1;
globalThis.evaluationError=new Error('intentional evaluation failure');
throw globalThis.evaluationError;
