let n=0;process.on('exit',()=>{n++});try{process.exit('invalid')}catch(e){if(!(e instanceof TypeError)||e.code!=='ERR_INVALID_ARG_TYPE')throw e}if(n)throw Error('invalid emitted');process.exit(45);
