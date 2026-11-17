const value = await Promise.resolve(20).then(x => x + 1).then(x => x * 2);
if (value !== 42) throw new TypeError('fixture result');
