# Manual TLS over IOCP probe

Keep the three sources together. The read-only checkout must contain
scripts/m42/iocp/probe.c, src/nt_completion.h and scripts/m41/toolchain.sh.
Build in a fresh directory on Ubuntu 22.04 using the local pinned inputs.

```sh
# S is the checkout root, R contains the pinned .cache directory.
bash "$S/scripts/m42/iocp-tls/build.sh" "$S" "$R/.cache" replay provider
```

The optional last argument points to a preserved m4_provider.build output
with upstream/ headers and lib/ archives for both architectures. Omit it
to rebuild via scripts/m4_provider.py with local CMake, Ninja and the
cached release archive. OpenSSL generates disposable one-day credentials
via scripts/m4_tls_test.py. Never check in the generated keys.

On Windows x64, run the same bytes. The consumer checks the SHA-256 before
and after both processes, limits each to ten seconds and requires both
zero exit status and the matching success marker.

```powershell
python -B "$S/scripts/m42/iocp-tls/windows.py" replay
```

## Interpretation

The renamed main reuses the TCP probe's slots, AcceptEx, ConnectEx,
transfer, packet checks, retirement and cleanup. One thread drives both
Mbed TLS peers and IOCP. Each BIO pins a ciphertext slice in its socket's
slot until dequeue. Even inline success yields WANT. A send retry checks
the completed prefix against the caller's bytes. A receive copies only
completed bytes. Handshake peers progress in packet order.

The client requires the fixture CA, hostname and HTTP/1.1 ALPN. Each peer
must return both WANT codes during handshake. After checking distinct
payloads in both directions the owner arms two TLS reads, explicitly
cancels and drains one, then leaves the other for shutdown. Both must abort.
Cleanup requires an empty queue and balanced operation and socket counts.

The negative process changes the validation name and requires the specific
hostname mismatch flag. Fatal verification can leave an alert send and
peer I/O outstanding. Retire both sides and drain cancellation or late
success in either order without reentering TLS.

Standalone calloc/free hooks replace Runtime accounting. This tests
serialized application records and one operation per endpoint. WANT_WRITE
reflects the completion rule. Socket saturation, simultaneous read/write
on one endpoint, graceful TLS close, QuickJS integration, performance and
endurance remain outside scope.

## Observed Windows run

2026-12-19, WSL Ubuntu 22.04.5 x64 producer and native Windows 11 AMD64
build 22000 consumer. The APE SHA-256 before and after both cases was
`b21a84f04efc5318c7f6405516f10948fae326ed78ca6cbf7414d6bd03fd96d8`.
The source checkout was at d2583a67. Mbed TLS 4.1.2 and TF-PSA-Crypto
1.1.2 came from the local M4.2 result build at 5364e285. Both architectures'
archives were reused. All 97 files in the copied include trees matched the
locked source archive. The offline rebuild option was not exercised.

| Case | TLS observation | Submitted / drained | Retired I/O |
| --- | --- | --- | --- |
| localhost | TLS 1.3, HTTP/1.1, verify flags 0 | 80 / 80 | 2 aborted receives |
| wrong.invalid | certificate verification error −9984, mismatch flag 4 | 46 / 46 | 2 late sends, 5 and 7 bytes |

The client returned WANT_READ 20 times and WANT_WRITE 9 times during
the valid handshake. The server returned them 10 and 15 times. Each
direction carried 257 checked plaintext bytes. Both runs closed all
three sockets. Counts describe this run and can vary with packet order.
