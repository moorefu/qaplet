Promise.resolve().then(()=>{try{process.exit(34)}finally{throw Error('finally')}}).catch(()=>{throw Error('catch')}).finally(()=>{throw Error('promise finally')});
