import { spawn } from 'node:child_process';

const [directory, childPath, ...prefix] = process.argv.slice(2);
const original = process.cwd();
const windows = process.platform === 'win32';
const cases = [];

function observe(child, name) {
  child.on('error', error => { throw error; });
  child.on('close', (code, signal) => {
    if (code !== 37 || signal !== null) throw Error(name + ' native status ' + code + '/' + signal);
    cases.push(name);
    if (cases.length === 2) process.stdout.write('spawn context: relative PATH, frozen env and cwd, exact argv\n');
  });
}

process.chdir(directory);
process.env.PATH = 'bin';
process.env.QAPLET_SNAPSHOT = 'frozen';
delete process.env.QAPLET_AFTER_CREATE;
observe(spawn('qaplet-probe', [...prefix, '--snapshot', ...(windows ? [] : ['unused'])]), 'PATH and snapshot');
process.env.PATH = 'missing';
process.env.QAPLET_SNAPSHOT = 'mutated';
process.env.QAPLET_AFTER_CREATE = 'late';
process.chdir(original);

const exactArgs = ['', '参数 空格', 'two words', 'quote"double', 'slash\\tail\\',
  'literal&|;$()<>*', "apostrophe'"];
observe(spawn('./bin/' + childPath, [...prefix, '--node-inputs', ...exactArgs], {
  cwd: directory,
  env: { QAPLET_ONLY: '完整 值', QAPLET_CWD: directory },
  stdio: 'ignore',
  shell: false
}), 'cwd, env and argv');

process.on('exit', () => {
  if (cases.length !== 2) process.exitCode = 1;
});
