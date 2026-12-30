[Home](../README.md) / Recovery guide

# Recovery guide

Use the original Galaxy Fit **SM-R370** only. The Fit e, Fit2 and Fit3 are outside the scope of this procedure. The tools require a booting band and an accessible BLE update service. A pairing failure alone does not establish a firmware fault.

## Prepare the band

- Back up any data you can still access. Use only a band you own or have permission to repair.
- Charge the band fully, keep it in its cradle near the adapter and plug the computer into power. The tools cannot verify battery charge.
- Disable sleep for the duration of the procedure. Allow at least 30 uninterrupted minutes.
- Turn off Bluetooth on competing phones and quit other BLE clients. Keep other Galaxy Fit bands out of range.
- Check the exact name on the band. Replace `ABCD` throughout with its four uppercase hexadecimal characters. They help select a device but cannot authenticate it.

## Install

Open a terminal in the repository root. Use Python 3.11 or later and a BLE adapter capable of 244-byte writes without response.

**macOS or Linux**

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Allow Bluetooth access for your terminal on macOS. On Linux, use a current BlueZ installation with access to the system D-Bus.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If local policy blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` in every command. There is no need to change execution policy.

## 1. Read the current firmware

```sh
python fit.py check --id ABCD
```

The scan takes 12 seconds. Continue only on `SM-R370 R370XXU0ATD2`. If the result is `R370XXU0ATI1`, the update is already installed. No supported rollback or same-version reinstall exists in this project.

## 2. Verify your firmware offline

Use your own authorized copy of `OFFICIAL-SM-R370-TI1-FW.zip`. The [source record](../NOTICE.md#firmware-provenance) identifies the Samsung download and the exact SHA-256 digest. The original release notes say TI1 removes the calorie and caffeine widgets. Consider that change before continuing.

Keep the ZIP unmodified. Examples assume the file is in the repository root. An absolute path outside the repository works too.

```sh
python fit.py verify --zip OFFICIAL-SM-R370-TI1-FW.zip
```

This step uses only the Python standard library. It checks the ZIP and both complete data streams before any Bluetooth access. A mismatch is a hard stop. Never edit the expected hashes to admit another file.

## 3. Check the update service

```sh
python fit.py preflight --id ABCD
```

This command reads the model, starting firmware, SUOTA characteristics, status and payload capacity. It waits three seconds and reads the firmware again. It sends no update commands and does not subscribe to notifications. A successful preflight cannot guarantee delivery during the transfer.

**Choose one client.** On macOS, the [Swift reference](macos.md) follows the successful run most closely. For the experimental Python client, continue below. Do not start both.

## 4. Authorize the Python transfer

> [!CAUTION]
> This step writes persistent firmware. Data loss and permanent device failure are possible. Keep the computer awake, the band charging and the adapter connected until the reboot.

```sh
python fit.py flash --id ABCD --zip OFFICIAL-SM-R370-TI1-FW.zip
```

When prompted, type `FLASH ABCD` with your own uppercase ID. The client requires an interactive terminal and repeats the file and device checks on this run. It sends resources first, then the program. Progress counts bytes acknowledged by the band. Neither an accepted image nor a reboot request proves the new firmware booted.

## 5. Confirm on a fresh connection

Wait for the restart and for the band to advertise again. If its name changed, confirm the new identifier on the band before proceeding.

```sh
python fit.py check --id ABCD
```

Look for `SM-R370 R370XXU0ATI1`. Confirm that the display responds and normal functions work. Close the recovery client before reconnecting a phone. An incompatible mobile app may still prevent pairing.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Blank display or no advertisement | Check charging and power first. This tool needs a running BLE stack. |
| No match or multiple matches | Check the ID and permissions. Isolate the target and disconnect other clients. |
| Weak signal or short writes | Move closer. Check the driver, BLE stack and adapter. Keep the 244-byte requirement. |
| Different version, service or status | Stop. Do not force a write or change the device checks. |
| Timeout or disconnect before both images are accepted | Keep power connected. Record the last confirmed step privately. Use only `check` once the band is available. If uncertain, contact [Samsung support](https://www.samsung.com/de/support/model/SM-R370NZSADBT/). |
| Disconnect immediately after the reboot request | This happened in the successful run. Wait for restart and read the version on a new connection. |
| No TI1 reading after reboot | Treat the result as unconfirmed. There is no automatic retry, resume or rollback. |

Preserve any logs locally. Before requesting help, remove names, timestamps, account information, device IDs, addresses, paths and other nearby devices.
