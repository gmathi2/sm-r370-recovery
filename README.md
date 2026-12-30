# Galaxy Fit recovery

Recover a Samsung Galaxy Fit **SM-R370** over Bluetooth Low Energy when the band starts and advertises, but phone pairing fails.

[Recovery guide](docs/recovery.md) · [macOS reference](docs/macos.md) · [Transfer record](docs/protocol.md) · [Testing](docs/testing.md) · [Sources and rights](NOTICE.md)

> [!IMPORTANT]
> Only **R370XXU0ATD2 → R370XXU0ATI1** is supported. If the band already reports TI1, stop here. This tool cannot revive a band that no longer exposes its Bluetooth services.

## Start with a read-only check

Use Python 3.11 or later in a [virtual environment](docs/recovery.md#install). Replace `ABCD` with the four hex digits shown in your band's Bluetooth name, for example `Galaxy Fit (ABCD)`.

```sh
python -m pip install -r requirements.txt
python fit.py check --id ABCD
```

| Result | Next step |
| --- | --- |
| `SM-R370 R370XXU0ATI1` | The target version is installed. Test the band normally. |
| `SM-R370 R370XXU0ATD2` | Follow the [recovery guide](docs/recovery.md) to check the file and the BLE link. |
| Another version, no match or an error | Stop and consult [troubleshooting](docs/recovery.md#troubleshooting). |

## Choose an implementation

| Implementation | Evidence | Best use |
| --- | --- | --- |
| [Swift / CoreBluetooth](macOS/Transfer.swift) | One confirmed recovery on a Mac with the original build. The packaged source has been rebuilt and tested offline. | Closest match to the [recorded procedure](docs/macos.md) |
| [Python / Bleak](fit.py) | Offline transfer and failure tests on macOS. Designed for macOS, Windows and Linux. Live BLE behavior remains unverified. | Inspection, simulation and experimental recovery |

## What worked

A band stuck at the pairing screen accepted both firmware images. After reboot, a **new Bluetooth connection** returned `R370XXU0ATI1` and the owner confirmed normal operation.

| To reboot request | Data confirmed | Blocks | BLE data writes |
| ---: | ---: | ---: | ---: |
| 16 min 45 s | 22,544,671 bytes | 4,621 | 92,398 |

See the [case record and protocol](docs/protocol.md) for timings, checksums and the order of writes. A single recovery cannot establish a success rate.

> [!WARNING]
> A failed update can erase data or permanently disable the band. Prefer Samsung's supported update path whenever available. This independent project contains no firmware, vendor applications, device IDs or raw logs. Review the [rights notice](NOTICE.md) before obtaining or sharing any files.
