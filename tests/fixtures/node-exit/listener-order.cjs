let n=0;process.on('exit',c=>{if(c!==38||n++)throw Error('first')});process.on('exit',c=>{if(c!==38||n++!==1)throw Error('second')});process.exit(38);
