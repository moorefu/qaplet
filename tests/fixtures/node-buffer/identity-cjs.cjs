const actual=require('buffer'),prefixed=require('node:buffer'),original=Buffer;
const assert=(ok,message)=>{if(!ok)throw new Error(message);};
assert(actual===prefixed&&actual.Buffer===original,'CJS/global Buffer identity');
assert(actual.Buffer.from('é').toString('hex')==='c3a9','CJS real provider');
import('node:buffer').then(namespace=>{
  assert(namespace.Buffer===original&&namespace.default===actual,'CJS/ESM identity');
  require.cache.buffer={exports:{spoof:true},loaded:true};
  assert(require('buffer').spoof===true&&require('node:buffer')===actual,'bare cache/prefix separation');
  delete require.cache.buffer;assert(require('buffer')===actual,'original cache identity restored');
  actual.Buffer=class Replacement{};
  assert(namespace.Buffer===original&&namespace.default.Buffer===actual.Buffer&&Buffer===original,'named binding and mutable default');
  actual.Buffer=original;
});
