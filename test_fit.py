import hashlib
import os
import unittest
from pathlib import Path

import fit


class Band:
    def __init__(self, fail=False):
        self.fail = fail
        self.control = []
        self.received = []
        self.packets = 0
        self.blocks = 0
        self.length = 0
        self.remaining = 0

    async def start_notify(self, key, fn):
        assert key == "status"
        self.notify = fn

    async def write_gatt_char(self, key, data, response):
        if key == "data":
            assert not response and 0 < len(data) <= 244
            if self.remaining == 0:
                self.remaining = self.length
            self.remaining -= len(data)
            assert self.remaining >= 0
            self.received[-1].update(data)
            self.packets += 1
            if not self.remaining:
                self.blocks += 1
                self.notify(None, [4 if self.fail else 2])
            return
        assert response
        self.control.append((key, data.hex()))
        if key == "size":
            self.received.append(hashlib.sha256())
        if key == "len":
            self.length = int.from_bytes(data, "little")
        if key == "mem":
            if data[-1] == 19:
                self.notify(None, [16])
            if data[-1] == 254:
                assert self.remaining == 0
                self.notify(None, [2])


async def skip(_):
    pass


async def run(b, images):
    await fit.transfer(b, {k: k for k in fit.UUID}, images, skip)


class Tests(unittest.IsolatedAsyncioTestCase):
    def test_bad_zip(self):
        with self.assertRaises(ValueError):
            fit.load(Path(__file__))

    async def test_error_stops_before_end(self):
        b = Band(True)
        with self.assertRaises(ValueError):
            await run(b, [memoryview(bytes(5000))])
        self.assertEqual(b.blocks, 1)
        self.assertEqual(b.control[-1], ("len", "1013"))

    async def test_small(self):
        b = Band()
        await run(b, [memoryview(bytes(4881)), memoryview(bytes(529))])
        self.assertEqual(b.packets, 24)
        self.assertEqual(b.blocks, 3)
        self.assertEqual(b.control[-1], ("mem", "000000fd"))

    @unittest.skipUnless(
        os.getenv("FIT_ARCHIVE"), "Set FIT_ARCHIVE to test the original ZIP"
    )
    async def test_full(self):
        b = Band()
        await run(b, fit.load(Path(os.environ["FIT_ARCHIVE"])))
        self.assertEqual(
            [x.hexdigest() for x in b.received], [x[-1] for x in fit.FILES]
        )
        self.assertEqual((b.blocks, b.packets), (4621, 92398))
        start = [
            ("size", "1d015801"),
            ("mem", "00000013"),
            ("gpio", "00030605"),
            ("len", "1013"),
        ]
        self.assertEqual(
            b.control,
            start
            + [("len", "5e0d"), ("mem", "000000fe")]
            + start
            + [("len", "1102"), ("mem", "000000fe"), ("mem", "000000fd")],
        )

    async def test_wait_for_adapter(self):
        b = Band()
        states = iter([False, False, True, True])
        await fit.transfer(
            b,
            {k: k for k in fit.UUID},
            [memoryview(bytes(5))] * 2,
            skip,
            lambda: next(states),
        )
        self.assertEqual(b.packets, 2)
        self.assertEqual(b.blocks, 2)

    async def test_second_image_failure_never_reboots(self):
        b = Band()

        async def fail_next_image(_):
            b.fail = True

        with self.assertRaises(fit.RecoveryError):
            await fit.transfer(
                b, {k: k for k in fit.UUID}, [memoryview(bytes(8))] * 2, fail_next_image
            )
        self.assertEqual(b.control.count(("mem", "000000fe")), 1)
        self.assertNotIn(("mem", "000000fd"), b.control)
