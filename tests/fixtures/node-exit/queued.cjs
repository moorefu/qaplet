Promise.resolve().then(()=>{throw Error('queued callback')});process.exit(51);
