"""Offline inspection and opt-in BLE recovery for one SM-R370 firmware pair."""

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


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def load(path):
    with Path(path).open("rb") as stream:
        require(
            hashlib.file_digest(stream, "sha256").hexdigest() == ZIP_HASH,
            "Falsches ZIP oder beschädigter Download",
        )
        stream.seek(0)
        images = []
        with zipfile.ZipFile(stream) as z:
            for name, size, xor, expected in FILES:
                require(z.getinfo(name).file_size == size, "Dateigröße")
                buf = bytearray(size + 1)
                with z.open(name) as part:
                    require(part.readinto(buf) == size, "Unvollständiges Image")
                buf[size] = xor
                require(
                    hashlib.sha256(buf).hexdigest() == expected,
                    "Datenprüfung fehlgeschlagen",
                )
                images.append(memoryview(buf).toreadonly())
    return images


def word(n, size=4):
    return n.to_bytes(size, "little")


def packets(block):
    for pos in range(0, len(block), PACKET):
        yield block[pos : pos + PACKET]


async def transfer(client, chars, images, pause=asyncio.sleep):
    events = asyncio.Queue()

    def notify(_, value):
        events.put_nowait(bytes(value))

    async def expect(value):
        got = await events.get()
        require(got == bytes([value]), f"Status {got.hex()} statt {value:02x}")

    async def control(key, n, width=4):
        require(events.empty(), "Unerwartete Meldung vor " + key)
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
                    require(events.empty(), "Vorzeitige Statusmeldung")
                    await client.write_gatt_char(chars["data"], packet, response=False)
                await expect(2)
            sent += len(block)
            now = time.monotonic()
            if now - last >= 5 or offset + len(block) == len(data):
                speed = sent / max(now - start, 0.001)
                print(
                    f"{sent}/{total + 2} Bytes bestätigt · {speed / 1000:.1f} kB/s · ca. {(total + 2 - sent) / speed:.0f} s verbleibend",
                    flush=True,
                )
                last = now
        async with asyncio.timeout(45):
            await control("mem", 0xFE000000)
            await expect(2)
        print("Image akzeptiert", flush=True)
        await pause(3.1)
    async with asyncio.timeout(30):
        await control("mem", 0xFD000000)


async def device(args, images):
    from bleak import BleakClient, BleakScanner
    from bleak.uuids import normalize_uuid_str

    found = await BleakScanner.discover(timeout=12, return_adv=True)
    name = f"Galaxy Fit ({args.id})"
    matches = [
        d
        for d, a in found.values()
        if (a.local_name or d.name) == name and 117 in a.manufacturer_data
    ]
    require(len(matches) == 1, "Kein eindeutiges Band gefunden")
    require(
        next(a.rssi for d, a in found.values() if d is matches[0]) in range(-75, 0),
        "Band näher an den Adapter legen",
    )
    async with BleakClient(matches[0]) as client:
        async with asyncio.timeout(35):
            info = client.services.get_service(normalize_uuid_str("180a"))
            require(info is not None, "Geräteinfo fehlt")

            async def read(key):
                ch = info.get_characteristic(normalize_uuid_str(key))
                require(ch is not None, "Gerätewert fehlt")
                return (
                    bytes(await client.read_gatt_char(ch))
                    .rstrip(b"\x00")
                    .decode("ascii")
                )

            require(await read("2a24") == "SM-R370", "Falsches Modell")
            current = await read("2a26")
            print("SM-R370", current)
            if args.mode == "check":
                if current == NEW:
                    print("TI1 bestätigt. Kein Update nötig.")
                return
            require(current == OLD, "Nur ATD2 als Ausgangsversion zulässig")
            service = client.services.get_service(normalize_uuid_str("fef5"))
            require(service is not None, "Kein SUOTA-Dienst")
            chars = {k: service.get_characteristic(v) for k, v in UUID.items()}
            require(all(chars.values()), "Unvollständiger Dienst")
            for k, prop in {
                "size": "write",
                "mem": "write",
                "gpio": "write",
                "len": "write",
                "status": "notify",
                "data": "write-without-response",
            }.items():
                require(prop in chars[k].properties, "Eigenschaft fehlt bei " + k)
            for k, val in [
                ("version", bytes([13])),
                ("cap", word(PACKET, 2)),
                ("status", bytes([0])),
            ]:
                require(
                    await client.read_gatt_char(chars[k]) == val, "Abweichung bei " + k
                )
            await asyncio.sleep(3)
            require(
                chars["data"].max_write_without_response_size >= PACKET,
                "Bluetooth-Paketgröße zu klein",
            )
            require(await read("2a26") == OLD, "Versionswechsel")
        await transfer(client, chars, images)
    print("Neustart angefordert. Nach dem Neustart mit check prüfen.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["verify", "check", "flash"])
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--id", type=str.upper)
    args = parser.parse_args()
    images = None
    if args.mode != "check":
        require(args.zip, "--zip fehlt")
        images = load(args.zip)
        print("Archiv und beide Datenströme geprüft")
        if args.mode == "verify":
            return
    require(
        re.fullmatch("[0-9A-F]{4}", args.id or ""), "--id benötigt vier Hex-Zeichen"
    )
    if args.mode == "flash":
        require(
            input(
                "Risiko dauerhafter Schäden und Datenverlust. Band auf Ladegerät? Zur Freigabe FLASH und Bandkennung mit Leerzeichen eingeben: "
            )
            == "FLASH " + args.id,
            "Abgebrochen",
        )
    asyncio.run(device(args, images))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - hide private BLE identifiers at CLI boundary
        print(
            "Stopp:",
            type(exc).__name__,
            str(exc) if isinstance(exc, ValueError) else "",
            file=sys.stderr,
        )
        sys.exit(1)
