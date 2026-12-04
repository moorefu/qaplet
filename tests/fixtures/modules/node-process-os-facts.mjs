import os from 'node:os';
const facts={platform:os.platform(),arch:os.arch(),type:os.type(),release:os.release(),endianness:os.endianness(),EOL:os.EOL};
// Use the existing bounded exception output channel; no future console/stdio API.
throw 'QAPLET07_OS_FACTS '+JSON.stringify(facts);
