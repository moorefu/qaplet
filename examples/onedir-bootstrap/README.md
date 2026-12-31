# Offline Onedir bootstrap

This example selects a local Salt installation by publishing a JSON record.
It never starts Salt, edits system files, installs a service or downloads
anything. A consumer can use the `path` from `status` after checking `health`.
No system-wide command or symlink changes when the selection changes.

Use an installer-enabled Qaplet CLI and matching application host. From the
repository root on Ubuntu, package the entire example directory.

```sh
./qaplet.com pack examples/onedir-bootstrap -o setup.qjb
./qaplet.com compile setup.qjb -o setup.com
```

Take the QJB and CLI or just the standalone program to a **private, stable,
local working directory** with the original archives. Use a short path on
Windows. The following examples use Linux x64 inputs. On Windows use
`salt-3006.23-onedir-windows-amd64.zip` and
`salt-3008.6-onedir-windows-amd64.zip`. Linux arm64 uses
`linux-arm64.tar.xz` in place of `linux-x86_64.tar.xz`.

```sh
./qaplet.com run setup.qjb -- install box 3006.23 salt-3006.23-onedir-linux-x86_64.tar.xz
./setup.com status box
./setup.com upgrade box 3008.6 salt-3008.6-onedir-linux-x86_64.tar.xz
./setup.com health box
./setup.com rollback box
./setup.com switch box 3008.6
```

Use either launcher for every action. In PowerShell use `.\setup.com` or
`.\qaplet.com run setup.qjb --`. With WSL interop, use `bash ./setup.com`
or `bash ./qaplet.com` to select the Linux host.

## CLI contract

- `install ROOT VERSION ARCHIVE` initializes a new root or retries an
  installation with no committed version.
- `upgrade ROOT VERSION ARCHIVE` requires a later manifest entry. Both
  commands always extract and verify the supplied file in a fresh directory.
- `switch ROOT VERSION` selects a different installed release offline.
  `rollback ROOT` selects the previous one. A second rollback reverses it.
  Both check the selected files again and need no archive.
- `status ROOT` reports the selection. `health ROOT` also checks its files.
  Both leave pending intent and legacy ownership markers untouched.
  `recover ROOT` and other mutations check the last committed layout before
  clearing an interrupted activation. If it fails the check, the command
  reports `MANUAL_REPAIR_REQUIRED` and preserves the pending intent.

ROOT is one new directory name, such as `box`. ARCHIVE is a relative file
path using forward slashes. Components start with an ASCII letter or digit,
may also contain dots, underscores and hyphens, and cannot end in a dot.
Use ordinary directories and regular files. Avoid device names, links,
junctions and concurrent modification by other tools. Keep operator files
such as `box/config/minion` in the initially empty `config` directory.
The bootstrap never reads or rewrites that configuration.

Success emits one JSON line with `action`, `current`, `previous`, `path`,
`installed`, `pending`, `recovered` and `durability`. The last field reports
platform directory sync support, including `DIRECTORY_SYNC_ENOTSUP` on Windows. The path is relative to the working directory.
Missing selections are null. Installed records include the archive SHA-256,
entry count, uncompressed bytes and directory name. Errors go to stderr
with a nonzero exit. After any ambiguous I/O error, run `status` and `health`
before relying on a selection.

## Failure exercise

After installing 3006.23, run these commands before the normal upgrade.
Each flagged command should fail. Recovery reports 3006.23 with
`recovered: true`, and the last health check should still report 3006.23.

```sh
./setup.com upgrade box 3008.6 salt-3008.6-onedir-linux-x86_64.tar.xz --interrupt
./setup.com recover box
./setup.com upgrade box 3008.6 salt-3008.6-onedir-linux-x86_64.tar.xz --reject-health
./setup.com health box
```

Each activation accepts one optional test flag. `--interrupt` returns after
the real check with the intent still pending. `--reject-health` forces a
rejection after the check. To test a real mismatch in a disposable root,
change the inactive release's `salt/_version.txt` under Python site-packages
and try switching to it. The current selection must remain unchanged.

## Ownership and recovery

`journal.mjs` uses a permanent owner marker, a separate lock and a single `state.json`.
The first history record is current and the second is previous.
`transaction.mjs` journals intent before extraction, keeps committed history
intact while checking the candidate, then publishes the new history and
clears intent in one replacement. Each replacement uses a closed, fsynced
file on the same filesystem. Linux also syncs the containing directory.
Windows lacks directory sync. Recovery covers process interruption. It
does not guarantee payload durability across power loss.

On ordinary rejection, rollback checks the fresh slot and each completed
layer by device and inode. It removes the slot only after verifying it is
empty. Unknown or replaced entries stay isolated in the unpublished slot.
Cleanup failures are reported individually in `cleanupErrors` on the original
error (or a wrapper with the original value as `cause`). Recovery never
recursively deletes a persisted path.
Interrupted operations, replacement of an already installed release or I/O
errors can leave unreferenced directories consuming disk space. There is no
automatic pruning. Never edit the lock, journal or managed release trees
during normal use. An unrecognized root or invalid journal requires manual
inspection. The marker and schema checks assume a trusted private directory.

`salt.mjs` contains the release order and SHA-256 pins for the original
Salt Onedir release assets (3006.23 release asset digests and 3008.6
verified archive inventory). The host selects the pin, independent of the
local filename. Only Linux enables archive symlinks. The profile checks
the Salt launchers, Python 3.10 or 3.14 installation, Linux Python link
and executable bits, package scripts and exact version marker. This is a
file check. It neither verifies every installed byte on subsequent runs nor
measures daemon readiness.

## Reusing the file and cancellation primitives

Import writeAtomicSync from journal.mjs to publish a small record in an
existing, private local directory. Pass the directory, one portable file
name and bytes or text. Hold an application lock for read-modify-write.
The helper writes a new mode-0600 file, syncs and closes it, then calls
replaceSync. It never deletes the destination first or copies across
volumes. Replacement does not preserve the old file's mode or ACL.
On Windows an open handle or read-only destination can block publication.
After ERR_AFTER_REPLACE the new file is already selected. Check status and
health, inspect the cause and any staging residue before deciding what to
do next. If initialization, writing or a locked operation fails and cleanup also
fails, AggregateError keeps the operation error in cause and errors[0],
and the cleanup failure in errors[1]. A lock close failure after an
ERR_AFTER_REPLACE preserves the code and published flag at the outer level.

For a cooperative stop, pass a signal on the activation request to run.
The same signal is checked during extraction, alongside any layer signal,
and before committing after health checks. Synchronous extraction cannot
run timers. A worker can poll an external cancellation marker through an
aborted getter. The slot and payload identities are checked again after
the final poll, including for rollback. Activation and recovery return the
path used for health checks without calling the profile again after
publication. A late request cannot revoke a committed selection.
Recovery of a prior intent runs even when a new activation is cancelled.

A successful journal update followed by a lock-close failure reports
ERR_AFTER_REPLACE with published=true, even when closing was the only
failure. Check status and health before another mutation. Repeating a
rollback can reverse the selection. A read-only request or a recovery
with no pending intent reports the original close error. The CLI returns
1 for failures and includes the publication warning, primary cause and
cleanup details in a bounded message. It does not invoke getters or
serialize arbitrary callback exceptions.

The transaction reads each applicable request field once before locking.
Use stable readers, profiles and layer lists for the duration of the call.
A signal's aborted state remains live. Only install and upgrade consume
archives and layers. If activation and the previous version's health
check both fail, the AggregateError preserves the activation as cause
and errors[0], the verification error with its own cause as errors[1],
and any separate cleanupErrors. Recovery alone reports the failed
health check as the cause of MANUAL_REPAIR_REQUIRED.
