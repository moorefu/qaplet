for (let attempt=1;attempt<=2;attempt++) {
  let caught;
  try { require('./support-throw.js'); } catch(error) { caught=error; }
  if (!caught || globalThis.formatEffects !== attempt || globalThis.errorGetterEffects !== undefined) throw new Error('runtime exception retried format');
}
