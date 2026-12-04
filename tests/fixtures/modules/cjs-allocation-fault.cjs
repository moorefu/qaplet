import('host:cjs-fault').then(({arm}) => {
  arm();
  try { require('./cjs-cache-child.cjs'); } catch(e) {}
  for(const key of Object.keys(require.cache)) delete require.cache[key];
  try { require('./cjs-cache-child.cjs'); } catch(e) {}
});
