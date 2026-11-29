// SPDX-License-Identifier: MIT
import { Command, CommanderError } from 'commander';
import { readFile, writeFile } from 'node:fs/promises';
import process from 'node:process';

const program = new Command()
  .name('qaplet-transform')
  .description('Convert a UTF-8 text file to uppercase.')
  .version('1.0.0')
  .exitOverride()
  .requiredOption('-s, --source <path>', 'input text file')
  .requiredOption('-o, --output <path>', 'destination text file')
  .action(async ({ source, output }) => {
    let filename = source;
    try {
      const input = await readFile(source, 'utf8');
      filename = output;
      await writeFile(output, input.toUpperCase(), 'utf8');
    } catch (error) {
      if (!(error instanceof Error) || typeof error.code !== 'string') throw error;
      const syscall = error.syscall === undefined ? '' : ` (${error.syscall})`;
      process.stderr.write(`qaplet-transform: ${error.code}${syscall} ${JSON.stringify(filename)}\n`);
      process.exitCode = 2;
      return;
    }
    process.stdout.write('converted\n');
  });

try {
  await program.parseAsync(process.argv);
} catch (error) {
  if (!(error instanceof CommanderError)) throw error;
  process.exitCode = error.exitCode;
}
