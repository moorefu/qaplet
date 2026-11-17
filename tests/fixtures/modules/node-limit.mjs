try {
  await import('./' + 'x'.repeat(32769));
  throw new Error('path limit accepted');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
try {
  await import('node:qaplet-unprovided');
  throw new Error('unsupported module accepted');
} catch (error) {
  if (error.code !== 'ERR_QAPLET_UNSUPPORTED') throw error;
}
