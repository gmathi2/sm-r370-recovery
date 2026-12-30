[Home](../README.md) / Testing

# Offline validation

Install [the Python dependencies](recovery.md#install). The test suite uses a simulated band and never scans for devices. The full transfer test skips when `FIT_ARCHIVE` is unset. No test downloads firmware.

```sh
python -m unittest -v
```

## Include the real firmware locally

**macOS and Linux**

```sh
FIT_ARCHIVE=OFFICIAL-SM-R370-TI1-FW.zip python -m unittest -v
```

**Windows PowerShell**

```powershell
$env:FIT_ARCHIVE = 'OFFICIAL-SM-R370-TI1-FW.zip'
python -m unittest -v
Remove-Item Env:FIT_ARCHIVE
```

The simulated receiver hashes the data as delivered, compares both wire digests and checks all control writes against the reference sequence. It counts 4,621 block acknowledgements and 92,398 data writes. Other tests cover wrong files, duplicate advertisements and characteristics, invalid confirmations, model and version mismatches, adapter backpressure, packet limits and failure in either pass.

| Environment | Result |
| --- | --- |
| macOS, CPython 3.11.15 / 3.13.12 / 3.14.5, Bleak 3.1.0 | All 15 tests passed with the original ZIP on each interpreter |
| macOS, Swift / CoreBluetooth | [Build and offline self-test](macos.md#build-and-test-offline) passed for both images |
| Windows and Linux | No local platform or radio tests recorded |

The simulation exercises data ordering and stop conditions. It cannot validate OS Bluetooth drivers, RF reliability, peripheral flash storage or battery health. The only recorded live transfer used the original Swift build.

## Reproduce the preparation benchmark

```sh
python benchmark.py OFFICIAL-SM-R370-TI1-FW.zip
```

The benchmark warms the file cache and reports the median of five runs per method. On macOS with CPython 3.14.5, ZIP verification and image preparation took **16.7 ms**. Adding a separate Python XOR pass over both streams took the total to **182.7 ms**.

The client uses precomputed trailer bytes and checks the full transmitted SHA-256 digests. Packet slices share their underlying memory until they reach the BLE backend. The benchmark measures local preparation only. It establishes no increase in Bluetooth throughput. Block boundaries, acknowledgements and restart delays are preserved.
