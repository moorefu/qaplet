import childProcess, { execFile, type ChildProcess, type ExecFileError } from 'node:child_process';
import { execFile as bare } from 'child_process';

const signal = new AbortController().signal;
const child: ChildProcess = childProcess.execFile('owned', ['unicode'], {signal, timeout: 25, killSignal: 'SIGKILL'}, (error, stdout, stderr) => {
  const outcome: ExecFileError | null = error;
  const output: string = stdout + stderr;
  void [outcome, output];
});
bare('owned', {encoding: 'buffer', maxBuffer: Infinity}, (error, stdout, stderr) => {
  const outputs: [number, number] = [stdout.readUInt8(0), stderr.readUInt8(0)];
  const errorCode: string | number | null | undefined = error?.code;
  void [outputs, errorCode];
});
execFile('owned', {}, (_error, stdout) => { stdout.toUpperCase(); });
execFile('owned', [], {encoding: undefined}, (_error, stdout) => { stdout.readUInt8(0); });
execFile('owned', {encoding: undefined}, (_error, stdout) => { stdout.readUInt8(0); });
execFile<'buffer'>('owned', {encoding: 'buffer'}, (_error, stdout) => { stdout.readUInt8(0); });
execFile('owned', ['unicode'], {encoding: 'buffer'}, (_error, stdout) => { stdout.readUInt8(0); });
execFile('owned', () => {});
execFile('owned', []);
// @ts-expect-error Buffer output requires an explicit encoding in either options overload.
execFile<'buffer'>('owned', {}, () => {});
// @ts-expect-error Buffer output requires an explicit encoding in either options overload.
execFile<'buffer'>('owned', [], {}, () => {});
// @ts-expect-error Omitted encoding cannot select binary capture.
execFile<undefined>('owned', {}, () => {});
// @ts-expect-error Explicit undefined selects binary capture, including with strict optional property checks off.
execFile<'utf8'>('owned', {encoding: undefined}, () => {});
// @ts-expect-error execFile only launches a direct executable.
execFile('owned', {shell: true});
// @ts-expect-error SIGUSR1 is outside the selected child signal subset.
execFile('owned', {killSignal: 'SIGUSR1'});
void child;
