import process from 'node:process';
import os from 'node:os';
for(const [object,names] of [[process,['pid','platform','arch','version','versions','release']],[os,['EOL']]]) {
  for(const name of names) {
    const descriptor=Object.getOwnPropertyDescriptor(object,name),value=object[name];
    if(!descriptor || descriptor.writable!==false || !descriptor.enumerable || !descriptor.configurable) throw new Error('readonly identity descriptor');
    try {object[name]='changed';throw new Error('readonly identity assigned');}
    catch(error) {if(!(error instanceof TypeError) || error.code!==undefined) throw error;}
    if(object[name]!==value)throw new Error('readonly identity changed');
  }
}
