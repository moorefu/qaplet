# M4.1 R2 loopback experiments

Copy this directory as scripts/m41/others. The probes are standalone development instruments for the 7887c000 baseline. There is no change to Qaplet, QuickJS, the SDK, CI or the production input lock.

## Fixed inputs

Place the following two archives in the physical cache under sources/m41-others. The offline build validates inputs.sha256 before extraction and tree.sha256 before compilation. No download or installation is part of the build.

* [libev 4.33](https://dist.schmorp.de/libev/Attic/libev-4.33.tar.gz), libev-4.33.tar.gz, BSD-2-Clause option of the dual license. The run used [Debian's unmodified upstream archive](https://deb.debian.org/debian/pool/main/libe/libev/libev_4.33.orig.tar.gz) after the official host timed out. The SHA-256 matches [VideoLAN's lock for the official tarball](https://github.com/videolan/dvblast/blob/master/.gitlab-ci.yml).
* [c-ares 1.34.6](https://github.com/c-ares/c-ares/releases/download/v1.34.6/c-ares-1.34.6.tar.gz), c-ares-1.34.6.tar.gz, MIT. Obtained directly from the [project release list](https://c-ares.org/download/). This is a local digest pin. No PGP verification.
* Cosmocc 5.1.0 from Qaplet's cache at downloads/m31-5.1.0/asset-880037446.zip. The archive digest is the baseline toolchain lock. The build uses a private Ubuntu extraction. Set M41_TC to an absolute, already verified native extraction directory to reuse it. The shortcut only checks the driver and loaders in that tree.
* QEMU uses Qaplet's cached guest inputs with fixed hashes. It boots a temporary initramfs with no NIC. Only guest loopback is enabled.

## Short replay

Use absolute paths, a new result directory, and Ubuntu 22.04. The build needs make, unzip and standard GNU tools. Linux measurement needs strace. ARM64 needs qemu-system-aarch64, cpio and dpkg-deb. Keep the scratch directory in raw/build-dir available for execution. A fresh toolchain extraction takes approximately 1.4 GiB.

```bash
S="$PWD/scripts/m41/others"
C="$PWD/.cache"
P="$PWD/out/m41/others/replay"
bash "$S/build.sh" "$C" "$P"
bash "$S/linux.sh" "$P"
bash "$S/arm64.sh" "$P" "$C/guests/inputs"
```

On x64 Windows use PowerShell 7. The first invocation tests exactly the Ubuntu artifacts. The second samples the instrumentation variant. The Windows process waits for one byte at each checkpoint. Buffered getchar stalled on an open Windows pipe, so the original gets prefilled input and the instrumented variant uses read(0,...,1). Each executable is hashed before and after the run.

```powershell
$S = "$PWD/scripts/m41/others"
$P = "$PWD/out/m41/others/replay"
& "$S/windows.ps1" -OutDir $P -Prefill
& "$S/windows.ps1" -OutDir "$P/read-test"
python -B "$S/verify.py" "$P"
```

## Interpretation

minimal is an empty main. poll includes the measurement code, a real UDP socket, a one-byte self-datagram and timer. libev replaces the direct poll wait. cares and both use a local DNS responder on 127.0.0.1 and an ephemeral port. The client verifies the exact configured endpoint before any query. The fixture returns 127.0.0.42, drops the next request, then cancels a third request immediately. The third packet may already have been sent. It is never answered. Assertions check callback status, timer delivery and balanced watcher teardown.

There are no changes to either upstream tree. libs.mk builds standalone libev with only poll selected. ares_config.h supplies the Cosmopolitan POSIX feature set for all 91 c-ares library units. CARES_THREADS is absent. The single owner drives ARES_OPT_SOCK_STATE_CB and ares_timeout through ares_process_fd. A fixture-only linker wrapper skips ares_init_by_sysconfig. No OS resolver, registry DNS, hostname lookup service or external test endpoint is needed. Only one active DNS fd is supported by this fixture. No TCP fallback, IPv6, resolver discovery, parallel load, endurance or production API coverage is claimed.

Linux counts /proc/self/task and /proc/self/fd at explicit phases and subtracts the enumeration fd. Windows samples Process.Threads.Count and HandleCount externally. Compare within-process deltas. Snapshots cannot exclude short-lived workers or establish leak freedom. Size differences include the test harness and linker alignment.

## Optional portable packaging experiment

The portable subdirectory adds two lifecycle iterations and the baseline source-built ARM64 loader and alignment-preserving packer. This is a separate experiment. It needs the read-only checkout and its existing sources/ape-loader cache. The parent linux.sh and windows.ps1 run these artifacts directly. Use a new P and omit -Prefill.

```bash
bash "$S/portable/build.sh" "$C" "$P" "$B"
bash "$S/linux.sh" "$P"
bash "$S/portable/arm64.sh" "$P" "$C/guests/inputs" 4k
bash "$S/portable/arm64.sh" "$P" "$C/guests/inputs" 64k
# After Windows collection
python3 -B "$S/portable/verify.py" "$P"
```

B points at the baseline checkout. This uses the baseline's existing third_party/ape-helpers/patches/0001-preserve-load-alignment.patch on a scratch copy only. It uses an explicit Linux loader for MZ tools in subprocesses without changing system registrations.
