[Home](../README.md) / macOS reference

# macOS reference procedure

The original recovery used a Swift app with CoreBluetooth. This version keeps the transfer sequence, moves the band ID from source code to a runtime argument and exits after the link check succeeds. It has passed an offline rebuild and packet test. The [recorded run](protocol.md) used the original build.

## Build and test offline

Follow [preparation and verification](recovery.md) through step 2. Install Xcode Command Line Tools. From a clean working copy with the verified ZIP in the project root, run the following commands individually and stop on any error.

```sh
sh macOS/build.sh
unzip OFFICIAL-SM-R370-TI1-FW.zip '*.img' -d build
build/Transfer.app/Contents/MacOS/Transfer
```

The build script creates an ad hoc signed local app. It refuses to overwrite an existing app. Keep both images immediately beside `Transfer.app`. Starting the executable without arguments runs the offline self-test only.

```text
offline OK R370XXU0ATI1_rsrc.img blocks 4281 packets 85615 wire bytes 20889822
offline OK R370XXU0ATI1.img blocks 340 packets 6783 wire bytes 1654849
```

## Check the connection

Use the uppercase identifier of your own band in place of `ABCD`. Isolate the band first. The Swift app connects to the first matching advertisement.

```sh
open -n -W build/Transfer.app --args --check-link ABCD
cat build/transfer.log
```

Allow Bluetooth access when prompted. This check subscribes to status notifications without sending an image. Look for `notification enabled` and `link check passed`. Each launch replaces the log. Save any needed copy outside the project before continuing.

## Run the transfer

> [!CAUTION]
> The command below authorizes a live write immediately. There is no second prompt in the Swift app. Confirm the ID, stable power and successful link check first.

```sh
open -n -W build/Transfer.app --args --apply-TI1 ABCD
```

In a second terminal at the project root, use `tail -f build/transfer.log` to monitor progress. Leave the app running. The expected sequence is resource acceptance, program acceptance and a reboot request. A disconnect at reboot can be normal. The launcher exit code alone is insufficient to confirm success.

After reboot, follow [the fresh connection check](recovery.md#5-confirm-on-a-fresh-connection). Keep all build products and logs private.
