const { stdin } = process;
stdin.setRawMode('raw');
stdin.on('data', () => { throw new Error('unexpected terminal input'); });
stdin.once('close', () => {
  if (stdin.isRaw) throw new Error('raw mode after directional close');
  process.stdout.write('tty:input-closed\n');
});
stdin.destroy();
