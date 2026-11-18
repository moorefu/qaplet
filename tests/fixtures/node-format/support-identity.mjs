export const ordinal = globalThis.identityExecutions = (globalThis.identityExecutions || 0) + 1;
export const meta = import.meta;
if (import.meta.main !== false) throw new Error('dependency main');
