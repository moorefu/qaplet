if (typeof Error.captureStackTrace !== 'undefined')
  throw new Error('Node-mode stack capture leaked into legacy mode');
