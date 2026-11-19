process.on('exit',c=>{if(c!==41)throw Error('arg');process.exitCode=42});process.exit(41);
