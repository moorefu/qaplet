const stream = require('node:stream');
const { syncBuiltinESMExports } = require('node:module');

import('node:stream').then(namespace => {
  const originalWritable = stream.Writable;
  const originalStream = stream.Stream;
  function ReplacementWritable() {}
  function ReplacementStream() {}

  if (namespace.default !== stream || namespace.Writable !== originalWritable || namespace.Stream !== originalStream)
    throw new Error('Stream must share its canonical default and initial named exports');
  stream.Writable = ReplacementWritable;
  stream.Stream = ReplacementStream;
  if (namespace.Writable !== originalWritable || namespace.Stream !== originalStream)
    throw new Error('provider writes must leave named Stream exports alone until explicit sync');
  syncBuiltinESMExports();
  if (namespace.default !== stream || namespace.Writable !== ReplacementWritable || namespace.Stream !== ReplacementStream)
    throw new Error('explicit builtin sync must update the two named Stream exports');
  stream.Writable = originalWritable;
  stream.Stream = originalStream;
  syncBuiltinESMExports();
  if (namespace.Writable !== originalWritable || namespace.Stream !== originalStream)
    throw new Error('explicit builtin sync must restore both Stream named exports');
});
