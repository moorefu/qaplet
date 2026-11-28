import fs from 'node:fs';

let returned = false;
await new Promise((resolve, reject) => {
  fs.open('input.txt', 'r', (error, fd) => {
    if (error) return reject(error);
    try {
      if (!returned) throw new Error('open callback ran before return');
      const data = Buffer.alloc(8);
      const count = fs.readSync(fd, data, 0, data.length, null);
      fs.closeSync(fd);
      if (count !== 3 || data.toString('utf8', 0, count) !== 'abc') {
        throw new Error('open did not return a usable descriptor');
      }
      fs.writeFileSync('result.txt', 'open callback received abc');
      resolve();
    } catch (error) {
      reject(error);
    }
  });
  returned = true;
});
