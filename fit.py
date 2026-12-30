"""Galaxy Fit SM-R370 recovery | R370XXU0ATD2 to R370XXU0ATI1 only"""

import argparse
import asyncio
import hashlib
import re
import sys
import time
import zipfile
from pathlib import Path

OLD = "R370XXU0ATD2"
NEW = "R370XXU0ATI1"
ZIP_HASH = "d9ef7fab70e1efc5d3da35502d0b9908943f3b09d20e2af7bef5cc0727d11aab"
BLOCK, PACKET = 4880, 244
# Wire SHA-256 includes the final XOR byte. Order matters.
FILES = [
    (
        NEW + "_rsrc.img",
        20889821,
        0x63,
        "e93dfbbe81261a112969d48a66478a15df1e3e1aa6ed2be4d0bf82a9fa07edf8",
    ),
    (
        NEW + ".img",
        1654848,
        0x12,
        "d7b08fc44fcecc284d89e627b6b171122e334999de850757439f4faaa34076a3",
    ),
]
UUID = {
    "size": "8be5ea27-bf5b-47b2-a0a9-d3e2ec9e49e3",
    "mem": "8082caa8-41a6-4021-91c6-56f9b954cc34",
    "gpio": "724249f0-5ec3-4b5f-8804-42345af08651",
    "len": "9d84b9a3-000c-49d8-9183-855b673fda31",
    "data": "457871e8-d516-4ca1-9116-57d0b17b9cb2",
    "status": "5f78df94-798c-46f5-990a-b3eb6a065c88",
    "cap": "42c3dfdd-77be-4d9c-8454-8f875267fb3b",
    "version": "64b4e8b5-0de5-401b-a21d-acc8db3b913a",
}


class RecoveryError(ValueError):
    """A validation error that is safe to show without host or device identifiers."""


def require(cond, msg):
    if not cond:
        raise RecoveryError(msg)


def load(path: Path) -> list[memoryview]:
    """Verify the original ZIP and both complete wire images before any BLE scan."""
    with Path(path).open("rb") as stream:
        require(
            hashlib.file_digest(stream, "sha256").hexdigest() == ZIP_HASH,
            "Unexpected archive SHA-256. Use the unmodified Samsung TI1 ZIP.",
        )
        stream.seek(0)
        images = []
        with zipfile.ZipFile(stream) as z:
            for name, size, xor, expected in FILES:
                require(z.getinfo(name).file_size == size, "Image size mismatch.")
                buf = bytearray(size + 1)
                with z.open(name) as part:
                    require(part.readinto(buf) == size, "Incomplete image.")
                buf[size] = xor
                require(
                    hashlib.sha256(buf).hexdigest() == expected,
                    "Wire image SHA-256 mismatch.",
                )
                images.append(memoryview(buf).toreadonly())
    return images


def word(n, size=4):
    return n.to_bytes(size, "little")


def packets(block):
    for pos in range(0, len(block), PACKET):
        yield block[pos : pos + PACKET]


async def transfer(client, chars, images, pause=asyncio.sleep, ready=None):
    """Send exactly one block at a time and require an independent final ACK."""
    events = asyncio.Queue()

    def notify(_, value):
        events.put_nowait(bytes(value))

    async def expect(value):
        got = await events.get()
        require(
            got == bytes([value]),
            f"Unexpected status {got.hex()}, expected {value:02x}.",
        )

    async def control(key, n, width=4):
        require(events.empty(), "Unexpected notification before " + key)
        await client.write_gatt_char(chars[key], word(n, width), response=True)

    total = sum(len(m) - 1 for m in images)
    sent = 0
    start = last = time.monotonic()
    async with asyncio.timeout(30):
        await client.start_notify(chars["status"], notify)
    for index, data in enumerate(images):
        print(FILES[index][0], flush=True)
        async with asyncio.timeout(45):
            await control("size", total)
            await control("mem", 0x13000000)
            await expect(16)
            await control("gpio", 0x05060300)
        previous = 0
        for offset in range(0, len(data), BLOCK):
            block = data[offset : offset + BLOCK]
            async with asyncio.timeout(45):
                if len(block) != previous:
                    await control("len", len(block), 2)
                    previous = len(block)
                for packet in packets(block):
                    if ready is not None:
                        while not ready():
                            await asyncio.sleep(0.005)
                    require(events.empty(), "Unexpected notification before block end.")
                    await client.write_gatt_char(chars["data"], packet, response=False)
                await expect(2)
            sent += len(block)
            now = time.monotonic()
            if now - last >= 5 or offset + len(block) == len(data):
                speed = sent / max(now - start, 0.001)
                print(
                    f"{sent}/{total + 2} bytes confirmed | {speed / 1000:.1f} kB/s | ETA {(total + 2 - sent) / speed:.0f} s",
                    flush=True,
                )
                last = now
        async with asyncio.timeout(45):
            await control("mem", 0xFE000000)
            await expect(2)
        print("Image accepted", flush=True)
        await pause(3.1)
    async with asyncio.timeout(30):
        print(
            "Both images accepted. Requesting reboot. Verify with check after restart.",
            flush=True,
        )
        await control("mem", 0xFD000000)


def select_band(found, band_id):
    """Reject duplicate names before considering signal strength."""
    matches = [
        (dev, adv)
        for dev, adv in found.values()
        if (adv.local_name or dev.name) == f"Galaxy Fit ({band_id})"
        and 0x0075 in adv.manufacturer_data
    ]
    require(
        matches, "Band not found. Check the ID, charging cradle and other connections."
    )
    require(
        len(matches) == 1,
        "Multiple matches. Isolate the intended band before retrying.",
    )
    dev, adv = matches[0]
    require(-75 <= adv.rssi < 0, "Weak or invalid signal. Move closer to the adapter.")
    return dev


def characteristic(service, uuid):
    matches = [ch for ch in service.characteristics if ch.uuid == uuid]
    require(len(matches) == 1, f"Missing or ambiguous GATT characteristic {uuid}.")
    return matches[0]


async def inspect_device(client, mode, pause=asyncio.sleep):
    """Read identity and, for preflight or flash, validate SUOTA without writes."""
    from bleak.uuids import normalize_uuid_str

    info = client.services.get_service(normalize_uuid_str("180a"))
    require(info is not None, "Device Information service missing.")

    async def read(key):
        ch = characteristic(info, normalize_uuid_str(key))
        return bytes(await client.read_gatt_char(ch)).rstrip(b"\x00").decode("ascii")

    require(await read("2a24") == "SM-R370", "Wrong model. Only SM-R370 is supported.")
    current = await read("2a26")
    require(re.fullmatch(r"[A-Z0-9]{1,24}", current), "Unexpected firmware format.")
    print("SM-R370", current)
    if mode == "check":
        if current == NEW:
            print("TI1 confirmed. No update needed.")
        elif current != OLD:
            print("Unsupported starting firmware. Do not flash.")
        return None

    require(current == OLD, "Only ATD2 is eligible. No update attempted.")
    service = client.services.get_service(normalize_uuid_str("fef5"))
    require(service is not None, "SUOTA service missing.")
    chars = {key: characteristic(service, uuid) for key, uuid in UUID.items()}
    for key, prop in {
        "size": "write",
        "mem": "write",
        "gpio": "write",
        "len": "write",
        "status": "notify",
        "data": "write-without-response",
    }.items():
        require(prop in chars[key].properties, f"Missing {prop} property on {key}.")
    for key, val in [
        ("version", bytes([13])),
        ("cap", word(PACKET, 2)),
        ("status", bytes([0])),
    ]:
        require(
            await client.read_gatt_char(chars[key]) == val, f"Unexpected SUOTA {key}."
        )
    await pause(3)
    require(
        chars["data"].max_write_without_response_size >= PACKET,
        "Adapter cannot send 244-byte writes. Check the driver and BLE stack.",
    )
    require(await read("2a26") == OLD, "Firmware changed during preflight.")
    print("Preflight passed. No firmware data sent yet.", flush=True)
    return chars


async def device(args, images):
    from bleak import BleakClient, BleakScanner

    print("Scanning for 12 seconds...", flush=True)
    band = select_band(
        await BleakScanner.discover(timeout=12, return_adv=True), args.id
    )
    async with BleakClient(band) as client:
        async with asyncio.timeout(35):
            chars = await inspect_device(client, args.mode)
        if args.mode == "flash":
            ready = None
            if sys.platform == "darwin":
                # Bleak 3.1.0 exposes CBPeripheral as the first CoreBluetooth detail.
                # Writes without response return immediately even if the buffer is full.
                ready = getattr(band.details[0], "canSendWriteWithoutResponse", None)
                require(callable(ready), "CoreBluetooth flow control unavailable.")
            await transfer(client, chars, images, ready=ready)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode, help_text in [
        ("verify", "Verify the ZIP and both images offline"),
        ("check", "Read the band model and firmware version"),
        ("preflight", "Check update eligibility over BLE without writing firmware"),
        ("flash", "Write TI1 to an eligible ATD2 band after confirmation"),
    ]:
        command = commands.add_parser(
            mode, help=help_text, description=help_text, allow_abbrev=False
        )
        if mode in {"verify", "flash"}:
            command.add_argument(
                "--zip",
                type=Path,
                required=True,
                metavar="FILE",
                help="Original Samsung TI1 ZIP",
            )
        if mode != "verify":
            command.add_argument(
                "--id",
                type=str.upper,
                required=True,
                metavar="ABCD",
                help="Four hex digits in the advertised band name",
            )
    args = parser.parse_args(argv)
    if args.mode != "verify":
        require(
            re.fullmatch("[0-9A-F]{4}", args.id),
            "Expected four hexadecimal digits for --id.",
        )
    return args


def main(argv=None):
    args = parse_args(argv)
    images = None
    if args.mode in {"verify", "flash"}:
        images = load(args.zip)
        print("Archive and both wire images verified.")
        if args.mode == "verify":
            return
    if args.mode == "flash":
        require(sys.stdin.isatty(), "An interactive terminal is required to flash.")
        print(
            "Flashing can erase data or permanently disable the band. Keep it on its charger."
        )
        require(
            input(
                "Type FLASH followed by a space and the four-digit band ID to proceed: "
            )
            == "FLASH " + args.id,
            "Cancelled.",
        )
    asyncio.run(device(args, images))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - avoid printing private BLE identifiers
        messages = {
            FileNotFoundError: "File missing. Check the archive path.",
            ModuleNotFoundError: "Install the dependencies from requirements.txt.",
            TimeoutError: "Operation timed out. Check the last confirmed step before proceeding.",
            PermissionError: "Access denied. Check file and Bluetooth permissions.",
            KeyboardInterrupt: "Interrupted.",
        }
        message = (
            str(exc)
            if isinstance(exc, RecoveryError)
            else messages.get(
                type(exc), "See the troubleshooting guide before retrying."
            )
        )
        print(f"Stopped ({type(exc).__name__}). {message}", file=sys.stderr)
        sys.exit(1)
