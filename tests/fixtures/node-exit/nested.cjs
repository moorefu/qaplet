let n=0;function f(){try{process.exit(37)}finally{++n}}try{f()}finally{++n}if(n)throw Error('finally');
