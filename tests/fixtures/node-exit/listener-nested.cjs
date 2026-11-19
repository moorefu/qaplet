let n=0;process.on('exit',c=>{if(c!==39||n++)throw Error('first');process.exit(40);throw Error('listener tail')});process.on('exit',()=>{throw Error('late')});process.exit(39);
