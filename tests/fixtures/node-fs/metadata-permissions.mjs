import fs from 'node:fs';

function denied(operation, syscall, path) {
  try { operation(); }
  catch (error) {
    if (error.constructor === Error && error.code === 'EACCES' && error.syscall === syscall && error.path === path) return;
    throw error;
  }
  throw new Error(`Expected EACCES for ${syscall}`);
}

denied(() => fs.statSync('permission-denied/file'), 'stat', 'permission-denied/file');
denied(() => fs.accessSync('permission-denied', fs.constants.R_OK), 'access', 'permission-denied');
denied(() => fs.readdirSync('permission-denied'), 'scandir', 'permission-denied');
denied(() => fs.mkdirSync('permission-readonly/new'), 'mkdir', 'permission-readonly/new');
denied(() => fs.unlinkSync('permission-readonly/file'), 'unlink', 'permission-readonly/file');
if (!fs.existsSync('permission-readonly/file') || fs.existsSync('permission-readonly/new')) throw new Error('unexpected side effects');
