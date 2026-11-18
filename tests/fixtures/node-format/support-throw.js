globalThis.formatEffects=(globalThis.formatEffects || 0)+1;
const error=new Error('ordinary execution error');
Object.defineProperty(error,'name',{get(){globalThis.errorGetterEffects=(globalThis.errorGetterEffects || 0)+1; return 'SyntaxError';}});
throw error;
