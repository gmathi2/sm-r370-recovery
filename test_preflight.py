"""Simulate discovery and device information without accessing a BLE adapter."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from bleak.uuids import normalize_uuid_str

import fit


def candidate(rssi=-60, vendor=117):
    return object(), SimpleNamespace(
        local_name="Galaxy Fit (ABCD)", manufacturer_data={vendor: b""}, rssi=rssi
    )


class DiscoveryTests(unittest.TestCase):
    def test_select_one(self):
        band = candidate()
        self.assertIs(fit.select_band({0: band}, "ABCD"), band[0])

    def test_reject_ambiguous_or_unusable_advertisements(self):
        for devices in [
            [],
            [candidate(vendor=0)],
            [candidate(-76)],
            [candidate(), candidate(-90)],
        ]:
            with self.subTest(count=len(devices)), self.assertRaises(fit.RecoveryError):
                fit.select_band(dict(enumerate(devices)), "ABCD")

    def test_invalid_identifier(self):
        for value in ("123", "12345", "GGGG", "12 3"):
            with self.subTest(value=value), self.assertRaises(fit.RecoveryError):
                fit.parse_args(["check", "--id", value])

    def test_wrong_confirmation_never_scans(self):
        with (
            patch("fit.load"),
            patch("fit.device") as device,
            patch("sys.stdin.isatty", return_value=True),
            patch("builtins.input", return_value="FLASH FFFF"),
            self.assertRaises(fit.RecoveryError),
        ):
            fit.main(["flash", "--zip", "unused", "--id", "ABCD"])
        device.assert_not_called()


class FakeClient:
    def __init__(self):
        self.info = []
        self.suota = []
        self.fields = {}
        values = {
            "2a24": b"SM-R370\0",
            "2a26": fit.OLD.encode(),
            "version": b"\x0d",
            "cap": b"\xf4\x00",
            "status": b"\0",
        }
        for key in ["2a24", "2a26", *fit.UUID]:
            field = SimpleNamespace(
                uuid=fit.UUID[key] if key in fit.UUID else normalize_uuid_str(key),
                value=values.get(key),
                max_write_without_response_size=244,
                properties=["write", "notify", "write-without-response"],
            )
            self.fields[key] = field
            (self.suota if key in fit.UUID else self.info).append(field)
        self.services = self

    def get_service(self, uuid):
        if uuid == normalize_uuid_str("180a"):
            return SimpleNamespace(characteristics=self.info)
        if uuid == normalize_uuid_str("fef5"):
            return SimpleNamespace(characteristics=self.suota)
        return None

    async def read_gatt_char(self, ch):
        return ch.value


class PreflightTests(unittest.IsolatedAsyncioTestCase):
    async def test_preflight_succeeds_without_write_api(self):
        result = await fit.inspect_device(FakeClient(), "preflight", AsyncMock())
        self.assertEqual(set(result), set(fit.UUID))

    async def test_check_reads_ti1_without_suota(self):
        client = FakeClient()
        client.suota.clear()
        client.fields["2a26"].value = fit.NEW.encode()
        self.assertIsNone(await fit.inspect_device(client, "check"))

    async def test_reject_mismatch_before_transfer(self):
        for key, attr, value in [
            ("2a24", "value", b"SM-R375"),
            ("2a26", "value", fit.NEW.encode()),
            ("2a26", "value", b"UNKNOWN"),
            ("version", "value", b"\x01"),
            ("status", "value", b"\x02"),
            ("cap", "value", b"\x14\x00"),
            ("data", "max_write_without_response_size", 20),
            ("data", "properties", []),
        ]:
            client = FakeClient()
            setattr(client.fields[key], attr, value)
            with self.subTest(key=key, attr=attr), self.assertRaises(fit.RecoveryError):
                await fit.inspect_device(client, "flash", AsyncMock())

    async def test_duplicate_characteristic(self):
        client = FakeClient()
        client.suota.append(client.suota[0])
        with self.assertRaises(fit.RecoveryError):
            await fit.inspect_device(client, "flash", AsyncMock())

    async def test_version_change_during_settle(self):
        client = FakeClient()

        async def change(_):
            client.fields["2a26"].value = fit.NEW.encode()

        with self.assertRaises(fit.RecoveryError):
            await fit.inspect_device(client, "flash", change)
