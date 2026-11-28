if (typeof process.setUncaughtExceptionCaptureCallback !== 'undefined' ||
    typeof process.hasUncaughtExceptionCaptureCallback !== 'undefined') {
  throw new Error('capture callback unexpectedly available');
}
try {
  require('node:domain');
} catch (error) {
  if (error.code === 'ERR_QAPLET_UNSUPPORTED') return;
  throw error;
}
throw new Error('domain unexpectedly available');
