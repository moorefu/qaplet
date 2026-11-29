# Original Clack configuration wizard

The wizard under `tests/fixtures/node-clack/` loads the six-node Clack graph
from the original Node package files. Place `cli.mjs`, `entry.mjs`, and
`wizard.mjs` next to the `node_modules` directory created by
[`npm_inputs.py`](npm-inputs.md). Run it with the public Node-mode CLI:

```sh
qaplet.com run --compat=node /path/to/app/cli.mjs -- /path/to/config.json
```

The wizard validates the label, asks for confirmation, and lets the user select
a format. It stages the UTF-8 JSON in the destination directory with a spinner
running and publishes it with a final rename. Declining, interrupting a prompt
or spinner, and reaching input EOF all have an explicit cancellation result.
The application passes an `AbortSignal` to Clack because original Clack leaves
its prompt promise unsettled when the input stream ends. The path prompt is
imported for its builtin closure and does not run.

## Native replay

Materialize and verify the pinned original npm inputs and use the original,
signed Node Oracle acquisition receipt. The replay driver checks the sealed
CLI and SDK hashes and the Oracle archive, executable and runtime profile. It
checks the application input inventory before and after replay. Provide fresh
output paths and the absolute cache paths from the physical main workspace.

```sh
python3 scripts/sdk_node_clack.py --supply "$clack_supply" --work "$clack_consumer"
python3 scripts/node_clack.py --supply "$clack_supply" --work "$clack_replay" \
  --npm-cache "$clack_npm_cache" --oracle-cache "$clack_oracle_cache" \
  --oracle-acquisition "$clack_oracle_receipt" \
  --consumer "$clack_consumer/qaplet-clack.com"
```

Build the C consumer on Ubuntu from the public header and static archives in
the supplied ZIP. Use that exact consumer and CLI on both hosts. On Windows,
use native Python and Windows paths for the same replay arguments. The driver
opens a private Console for each process and captures native screen buffer
frames, modes and code pages. Linux uses a controlling PTY and captures raw
bytes, terminal attributes and descriptor flags. EOF uses a real zero-byte
stdin file while terminal output remains attached. Raw Ctrl+C, actual Linux
SIGINT and SIGTERM, and actual Windows `CTRL_C_EVENT` each have their own
routes. The external C consumer also checks explicit SDK signal delivery,
stop and close during a raw prompt, and spinner cleanup after a recoverable
timer capacity error. Windows OS delivery of SIGTERM is marked `not_run`.
The Windows C consumer starts on the UTF-8, window-input Console profile used
by the APE startup routine. Its explicit application argv uses a relative
configuration path in the case directory.

The reports compare public outcomes and application side effects. They retain
the actual launch commands, terminal actions, elapsed wait, screen or terminal
logs, original input identities and configuration hash. Spinner frames and
application outcomes share the same output stream. The app checks its active
keypress, resize and process subscriptions on return. The SDK checks aggregate
listener counts after stream close and engine retirement, including the
persistent keypress observer Clack installs on the borrowed input. Validation
checks selected prompt and render order and exact config bytes.
