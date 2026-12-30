[Home](../README.md) / Transfer record

# Transfer record

One SM-R370 showed a Samsung splash screen, vibrated and advertised a four-character identifier. Two phones discovered the band but failed to complete pairing. The Mac could read its Device Information service and access the update service directly. The initial cause of the pairing failure remains unknown.

The following observations come from the original Swift transfer and a separate post-reboot read. Times are relative to process start. Device identifiers, addresses, machine names and wall-clock timestamps have been removed.

## Evidence

| Elapsed | Event | Observation |
| ---: | --- | --- |
| 2.17 s | Firmware read | `R370XXU0ATD2` |
| 5.56 s | Second firmware read | Same version, host payload limit 509 bytes |
| 5.62 s | Status notifications enabled | Resource pass started |
| 939.22 s | Resource image accepted | 4,281 blocks confirmed |
| 942.37 s | Program pass started | Same combined size declared again |
| 1,001.95 s | Program image accepted | 340 blocks confirmed |
| 1,005.11 s | Reboot requested | Both images accepted |
| 1,005.17 s | Link closed | CoreBluetooth disconnect code 7 |
| New connection | Device Information `2A26` | `R370XXU0ATI1` and SUOTA status `00` |

The owner subsequently confirmed normal operation. Average throughput through the reboot request was approximately 22.4 kB/s, including preparation, setup and pauses. The disconnection by itself was inconclusive.

## Image order and integrity

The ZIP stores the program first. **Send resources first.** Each transmitted image contains its original header, payload and one trailing XOR byte. XOR over the complete transmitted image equals zero.

| Image | Original bytes | Trailer | Wire bytes | Last block | Data writes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `R370XXU0ATI1_rsrc.img` | 20,889,821 | `63` | 20,889,822 | 3,422 | 85,615 |
| `R370XXU0ATI1.img` | 1,654,848 | `12` | 1,654,849 | 529 | 6,783 |

SHA-256 of extracted images

```text
cd757df8b1146c882b2e7f0d2dba010b8b54393cfd6c337107c48084b542069b  R370XXU0ATI1_rsrc.img
f08924b9d0b83ff7e4e7625f6da51f4bb539dc3a1fe53b64c756cc6df7253418  R370XXU0ATI1.img
```

SHA-256 including the trailer

```text
e93dfbbe81261a112969d48a66478a15df1e3e1aa6ed2be4d0bf82a9fa07edf8  resources
d7b08fc44fcecc284d89e627b6b171122e334999de850757439f4faaa34076a3  program
```

## State transitions

Read model `2A24` and firmware `2A26` under `180A`. For the update service `FEF5`, require version `0D`, payload capability `F4 00`, initial status `00` and host capacity of at least 244 bytes. The [Python source](../fit.py) lists the full characteristic UUIDs.

```mermaid
sequenceDiagram
    participant H as Host
    participant B as Band
    H->>B: Subscribe to status
    loop Resources, then program
        H->>B: Combined raw size and memory selection
        B-->>H: Ready (0x10)
        H->>B: GPIO configuration
        loop One block at a time
            H->>B: Block length when changed
            H->>B: Up to 20 data packets
            B-->>H: Block accepted (0x02)
        end
        H->>B: End image
        B-->>H: Image accepted (0x02)
        Note over H: Wait at least 3 seconds
    end
    H->>B: Reboot
    Note over H,B: Reconnect and read firmware
```

Control writes use responses. Data writes use the adapter's unacknowledged write path. The sender waits for an application-level acknowledgement after each block. Values below are hexadecimal bytes in transmission order.

| Field | Bytes | Meaning |
| --- | --- | --- |
| Size | `1D 01 58 01` | Both original images combined, excluding trailers |
| Memory selection | `00 00 00 13` | Begin each pass |
| GPIO | `00 03 06 05` | Configuration used in this run |
| Full block | `10 13` | 4,880 bytes, split into 244-byte writes |
| Short final blocks | `5E 0D` and `11 02` | Resources and program respectively |
| End image | `00 00 00 FE` | Wait for a separate acceptance notification |
| Reboot | `00 00 00 FD` | Only after both acceptances |

The Swift reference accepts ready status `01` or `10`. Python requires `10`, the value observed in both passes. The original log recorded progress samples and the first block length of each pass. Packet counts and final lengths are calculated from the images and checked by simulation. This is a reconstruction of one update path, not a general SUOTA specification.
