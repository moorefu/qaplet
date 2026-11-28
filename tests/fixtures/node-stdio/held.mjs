process.stdout.write('held native output\n', () => { throw new Error('late write callback'); });
process.on('beforeExit', () => { throw new Error('beforeExit during cleanup'); });
process.on('exit', () => { throw new Error('exit during cleanup'); });
await new Promise(() => {});
