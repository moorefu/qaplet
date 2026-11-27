process.on('exit',()=>{throw Error('exit-listener-boom')});process.exit(52);
