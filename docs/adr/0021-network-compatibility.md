# 0021 Optional Node compatibility on existing bounded providers

Local M4.4 experiment, 2026-12-19. Independent of the Connected Preview. No SDK ABI change.

## Decision

Use the existing generated registry and a Runtime-local compatibility factory. Keep assertion checks, query strings, console aliases, util warnings, HTTP method metadata and codec composition in JS. The factory acquires already-initialized prerequisites before applications run. It does not register a second module system, worker pool, or event loop. Keep independent stream classes out of the adapter. Reuse the existing Duplex implementation and the same owner. A Transform would add a second demand gate and can strand the writable callback at an exact readable watermark.

The optional crypto export accepts only a synchronous integer size up to 4096. A fresh ArrayBuffer is filled on the owner thread by the existing PSA provider. No random bytes are served from JS arithmetic or a cached block. The private call finishes before the Buffer is published. Provider failure discards the result. The ws client originally stopped at zlib and then at its random nonce. Neither observation warrants exposing unrestricted legacy digests or bypassing protocol checks.

Use the already linked zlib implementation. Signed window bits choose zlib, raw DEFLATE or gzip framing. Stream end and sync flush are distinct native actions. Finishing verifies the trailer and retires the codec. A sync flush drains pending output in either direction. It cannot imply that a stream has ended. JS cannot provide these wire formats using the old gzip-only parameter without implementing another compressor. No additional dependency or native stream class is needed.

## Ownership and limitations

Each duplex stream owns one codec. Explicit write, flush and finish actions share a budget of eight iterator advances across operation boundaries. The next turn replenishes it. A dormant iterator and its pending immediate belong to the same write. Destruction cancels that immediate, closes native state synchronously and delivers the pending callback on the same internal checkpoint queue as earlier successes, before the close event. This reuses an existing private binding without adding a public scheduling primitive. The writable callback bounds the input borrow. Calls must not mutate or detach the input until that callback. Each native step borrows its input for that synchronous call only and emits one owned copy. The readable side signals demand. At high water the current iterator keeps the unread offset, with no asynchronous C pointer to a JS buffer. Termination releases native state, and the abort listener covers idle and stalled transforms. The existing 256 MiB input and cumulative output ceiling remains in force. The underlying engine and queue limits may be lower.

The adapter accepts windowBits, including the raw encoder's 8 to 9 promotion and header-selected windows for wrapped decoders. Z_SYNC_FLUSH retains history. The default Z_FULL_FLUSH drops encoder history. A flush callback runs before the next queued message can publish data. Reset runs in write order and reuses the zlib state through deflateReset or inflateReset. Reopening the codec in JS would replenish both lifetime budgets. Reusing the same token also preserves cancellation and teardown ownership. The protocol layer chooses where to remove or restore a sync marker and whether to reset after each message.

The remaining Node zlib options, other explicit flush flags, automatic format detection and gzip multi-member support are outside this subset. The Node differential in tests/fixtures/network/codec-messages.mjs covers the wire and callback boundaries. The Qaplet-only checks in tests/fixtures/network/codec-order.mjs cover cumulative limits and stalled cleanup. Neither unsupported flags nor unknown protocols silently turn into a successful decode. Public stream errors are observable through the stream and pipeline. Retain failures and use the short differential fixture in tests/fixtures/network/compat.mjs.

## Follow-up and rollback

Before promotion, decide which additions belong in the shared Node profile and complete corresponding API declarations. Registry entries are partial. A builtin export list alone is not compatibility evidence. Keep the scanner as a development tool while dynamic imports and conditional resolution can be unknown. Roll back by selecting the frozen M4.3 runtime. The M4.4 tests and observations remain independent of the release branch.
