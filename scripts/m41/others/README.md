# M4.1 R2 loopback experiments

Copy this directory as scripts/m41/others. The probes are standalone development instruments for the 7887c000 baseline. There is no change to Qaplet, QuickJS, the SDK, CI or the production input lock.

## Fixed inputs

Place the following two archives in the physical cache under sources/m41-others. The offline build validates inputs.sha256 before extraction and tree.sha256 before compilation. No download or installation is part of the build.

* [libev 4.33](https://dist.schmorp.de/libev/Attic/libev-4.33.tar.gz), libev-4.33.tar.gz, BSD-2-Clause option of the dual license. The run used [Debian's unmodified upstream archive](https://deb.debian.org/debian/pool/main/libe/libev/libev_4.33.orig.tar.gz) after the official host timed out. The SHA-256 matches [VideoLAN's lock for the official tarball](https://github.com/videolan/dvblast/blob/master/.gitlab-ci.yml).
* [c-ares 1.34.6](https://github.com/c-ares/c-ares/releases/download/v1.34.6/c-ares-1.34.6.tar.gz), c-ares-1.34.6.tar.gz, MIT. Obtained directly from the [project release list](https://c-ares.org/download/). This is a local digest pin. No PGP verification.
* Cosmocc 5.1.0 from Qaplet's cache at downloads/m31-5.1.0/asset-880037446.zip. The archive digest is the baseline toolchain lock. The build extracts a private C toolchain subset and converts MZ tools to x86-64 ELF with the pinned loader and assimilate. It checks the resulting ELF machine type before use.
* QEMU uses Qaplet's cached guest inputs with fixed hashes. It boots a temporary initramfs with no NIC. Only guest loopback is enabled.

## Short replay

Use absolute paths, a fresh output directory and Ubuntu 22.04. Keep the scratch path recorded in raw/build-dir until execution finishes. The build uses make, unzip, GNU binutils, Python 3 and the baseline checkout's source-built ARM loader and alignment-preserving packer. It requires the cached sources/ape-loader inputs and applies the baseline patch in scratch. Linux needs strace. ARM64 needs qemu-system-aarch64, cpio and dpkg-deb.

```bash
S="$PWD/scripts/m41/others"
C="$PWD/.cache"
P="$PWD/out/m41/others/replay"
B="$PWD"  # read-only Qaplet checkout with baseline helper recipe
bash "$S/build.sh" "$C" "$P" "$B"
bash "$S/linux.sh" "$P"
for page in 4k 64k; do
  bash "$S/arm64.sh" "$P" "$C/guests/inputs" "$page"
done
```

On x64 Windows use PowerShell 7 against the same output. The optional delay exercises the pipe handshake beyond the 120 ms DNS deadline. It defaults to zero.

```powershell
$S = "$PWD/scripts/m41/others"
$P = "$PWD/out/m41/others/replay"
& "$S/windows.ps1" -OutDir $P -QueryDelayMs 350
python -B "$S/verify.py" "$P"
python -B "$S/test_verify.py" "$P"
```

Every host records each APE's SHA-256 immediately before and after execution. ARM hashes inside the guest. Verification checks the current binaries, manifest and ordered execution records. The regression test mutates temporary log copies.

The single portable fixture runs two cycles. Windows uses --external for a one-byte acknowledgement per sample. The query checkpoint observes the third live socket just before synchronous cancellation. Neither the successful lookup nor the intentional timeout waits for process inspection.

## Interpretation

minimal is an empty main. poll includes the measurement code, a real UDP socket, a one-byte self-datagram and timer. libev replaces the direct poll wait. cares and both use a local DNS responder on 127.0.0.1 and an ephemeral port. The client verifies the exact configured endpoint before any query. The fixture returns 127.0.0.42, drops the next request, then cancels a third request immediately. The third packet may already have been sent. It is never answered. Assertions check callback status, timer delivery and balanced watcher teardown.

There are no changes to either upstream tree. libs.mk builds standalone libev with only poll selected. ares_config.h supplies the Cosmopolitan POSIX feature set for all 91 c-ares library units. CARES_THREADS is absent. The single owner drives ARES_OPT_SOCK_STATE_CB and ares_timeout through ares_process_fd. A fixture-only linker wrapper skips ares_init_by_sysconfig. No OS resolver, registry DNS, hostname lookup service or external test endpoint is needed. Only one active DNS fd is supported by this fixture. No TCP fallback, IPv6, resolver discovery, parallel load, endurance or production API coverage is claimed.

Linux counts /proc/self/task and /proc/self/fd at explicit phases and subtracts the enumeration fd. Windows samples Process.Threads.Count and HandleCount externally. Compare within-process deltas. Snapshots cannot exclude short-lived workers or establish leak freedom. Size differences include the test harness and linker alignment.
