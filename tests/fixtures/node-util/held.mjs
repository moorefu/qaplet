console.log('held %s output', 'native');
process.on('beforeExit', () => { throw new Error('beforeExit during cleanup'); });
process.on('exit', () => { throw new Error('exit during cleanup'); });
await new Promise(() => {});
