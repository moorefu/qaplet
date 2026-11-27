import('host:package').then(({act})=>{
(function(){require('one');const item=require.cache[require.resolve('one')];globalThis.retainedRequire=item.require;item.parent.children.length=0;delete require.cache[item.filename]})();
act('held');globalThis.retainedRequire=null;require.resolve('two');act('released');
});
