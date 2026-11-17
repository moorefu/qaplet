try {
  await import('./node-builtin-missing.mjs');
  throw new Error('missing export unexpectedly loaded');
} catch (error) {
  if (!(error instanceof SyntaxError) || error.code !== undefined) throw error;
}
