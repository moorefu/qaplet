import process, {argv,execPath} from 'node:process';
const expected=['arg one','C:\\qaplet07\\literal path','quote"double','trailing\\','ü😀'];
if(argv!==process.argv || execPath!==process.execPath || argv[0]!==execPath) throw new Error('launcher identity');
if(argv.length!==expected.length+2 || JSON.stringify(argv.slice(2))!==JSON.stringify(expected)) throw new Error('application argv bytes');
if(!argv[1].endsWith('node-process-argv.mjs') || !(process.platform==='win32' ? /^[A-Za-z]:\\/.test(argv[1]) : argv[1].startsWith('/'))) throw new Error('canonical entry argv');
