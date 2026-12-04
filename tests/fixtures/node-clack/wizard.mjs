// SPDX-License-Identifier: MIT
import { cancel, confirm, isCancel, select, spinner, text } from '@clack/prompts';
import { renameSync, unlinkSync } from 'node:fs';
import { open, writeFile } from 'node:fs/promises';
import process from 'node:process';

export async function configure(target) {
  let control = new AbortController();
  let reason;
  const interrupt = (cause) => {
    if (!reason) {
      reason = cause;
      control.abort();
    }
  };
  const eof = () => interrupt('EOF');
  const sigint = () => interrupt('SIGINT');
  const sigterm = () => interrupt('SIGTERM');
  const cancelled = (fallback = 'keypress', value) => {
    const cause = reason ?? fallback;
    cancel('Configuration cancelled');
    return { status: 'cancelled', cause, value };
  };

  process.stdin.once('end', eof);
  process.on('SIGINT', sigint);
  process.on('SIGTERM', sigterm);
  try {
    const label = await text({ message: 'Config label', signal: control.signal,
      validate: (value) => value?.trim() ? undefined : 'TRY-AGAIN' });
    if (isCancel(label) || reason) return cancelled('keypress', label);

    control = new AbortController();
    const accepted = await confirm({ message: 'Store config', signal: control.signal, initialValue: true });
    if (isCancel(accepted) || reason) return cancelled('keypress', accepted);
    if (!accepted) return cancelled('declined');

    control = new AbortController();
    const format = await select({ message: 'Pick format', signal: control.signal, options: [
      { value: 'plain', label: 'Plain' },
      { value: 'pretty', label: 'Pretty' },
    ] });
    if (isCancel(format) || reason) return cancelled('keypress', format);

    control = new AbortController();
    const progress = spinner({ delay: 50, signal: control.signal });
    progress.start('Saving');
    const stagedPath = `${target}.pending-${process.pid}`;
    let staged = false;
    try {
      await new Promise((resolve) => setTimeout(resolve, 300));
      if (reason) return cancelled();
      const file = await open(stagedPath, 'wx');
      staged = true;
      try {
        await writeFile(file, `${JSON.stringify({ label, format })}\n`);
      } finally {
        await file.close();
      }
      if (reason) return cancelled();
      renameSync(stagedPath, target);
      staged = false;
      progress.stop('Stored');
      return { status: 'stored', label, format };
    } catch (error) {
      progress.error('Save failed');
      throw error;
    } finally {
      if (staged) unlinkSync(stagedPath);
    }
  } finally {
    process.stdin.off('end', eof);
    process.off('SIGINT', sigint);
    process.off('SIGTERM', sigterm);
  }
}
