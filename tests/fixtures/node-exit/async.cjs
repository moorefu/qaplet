(async()=>{try{process.exit(32)}catch{throw Error('catch')}finally{throw Error('finally')}})();throw Error('outer');
