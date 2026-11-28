try { require('./core-spin.mjs'); }
catch { console.log('unexpected-catch'); }
finally { console.log('unexpected-finally'); }
console.log('unexpected-after');
