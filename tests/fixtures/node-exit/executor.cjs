new Promise(()=>{try{process.exit(33)}finally{throw Error('finally')}}).catch(()=>{throw Error('reject')});throw Error('outer');
