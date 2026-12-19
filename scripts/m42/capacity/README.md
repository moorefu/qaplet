# A5 local tail and capacity experiment

The extracted C benchmark reproduces the pre-review wait code at 5364e285b85371fcfcae0dedc44fe47f9661920b only. Set S and REV to that snapshot, not the post-review tree. Keep the benchmark files from this directory in src/. Results describe the supplied snapshot and the CLI identity in each summary separately.

Use a fresh scratch working directory shared by Windows and WSL. The commands below assume the A5 files are in its `src/` and the supplied CLI artifacts are at the relative paths shown. Keep LF endings. Run sequentially, with no parallel test jobs of your own. The Python standard library suffices. Supply a read-only checkout and the already provisioned Linux cosmocc bin directory. No dependency fetching, runtime build, system tuning or network service is needed.

## Ubuntu 22.04 x86-64

Set `S` to the checkout root as seen by WSL, `T` to the pinned cosmocc bin directory and `REV` to the full Git revision as seen by Windows. Use a fresh output name for every run. Leave process limits unchanged.

```sh
bash src/build.sh "$S" "$T" final "$REV"
python3 -B src/matrix.py probe final linux-probe
python3 -B src/matrix.py baseline ../../m41/reviewed/qaplet-one.com linux-baseline
python3 -B src/matrix.py candidate ../dev/qaplet-one.com linux-candidate
```

## Windows x64

Set `$S` to the same checkout's Windows path. Consume the original probe outputs and supplied CLIs. After all six runs, check source bytes against Git, compare APE and script digests across hosts, verify the matrix and recompute summary statistics from the samples.

```powershell
python -B src/matrix.py probe final windows-probe
python -B src/matrix.py baseline ../../m41/reviewed/qaplet-one.com windows-baseline
python -B src/matrix.py candidate ../dev/qaplet-one.com windows-candidate
python -B src/verify.py $S final matrix.csv windows-probe linux-probe windows-baseline linux-baseline windows-candidate linux-candidate
```

The probe uses real backend and wait headers and extracts watch, interest, observe and sleep code. The build checks source anchors. Recheck the extracted functions after any refactor. The mock owner accounts only for the epoll fd. It uses a TCP prefix in place of the idle wake fd. The 4096 version expands scratch arrays only for counts above the production limit. Keep both executables out of distribution.

Each case has one external Python peer process holding loopback connections and a fresh APE child. The driver sleeps for 2 ms before each measured echo. Index zero is warmup. `rtt_ns` measures request through receipt, `delay_ns` records peer sleep and `residual_ns` subtracts that interval pairwise. Summary values are in microseconds. CPU covers the idle window only. CLI 64 cases attempt a 65th socket before timing. Larger CLI counts are skipped. Probe EMFILE stops larger counts for that mode. Inspect `summary.json` for status, process outputs, limits and all samples. For smoke runs add e.g. `--rounds 5 --counts 1 63 64` to matrix.py. The verifier expects full counts and paired hosts.
