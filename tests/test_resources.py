import contextlib
import importlib
import importlib.util
import io
import sys
import unittest
import warnings
from unittest import mock

from backports.zoneinfo import ZoneInfoNotFoundError, _common, _tzpath

HAS_TZDATA_PKG = importlib.util.find_spec("tzdata") is not None


@contextlib.contextmanager
def _patch_resources(fake_resources):
    with contextlib.ExitStack() as stack:
        stack.enter_context(
            mock.patch.dict(
                sys.modules, {"importlib.resources": fake_resources}
            )
        )
        stack.enter_context(
            mock.patch.object(
                importlib, "resources", fake_resources, create=True
            )
        )
        yield


class ResourcesDeprecationTest(unittest.TestCase):
    def test_available_timezones_prefers_files_over_open_text(self):
        zones_entry = mock.Mock()
        zones_entry.open.return_value = io.StringIO("UTC\nAmerica/New_York\n")
        root = mock.Mock()
        root.joinpath.return_value = zones_entry

        fake_resources = mock.Mock(spec=["files", "open_text"])
        fake_resources.files.return_value = root
        fake_resources.open_text.side_effect = AssertionError(
            "open_text should not be called"
        )

        with _patch_resources(fake_resources):
            with mock.patch.object(_tzpath, "TZPATH", ()):
                zones = _tzpath.available_timezones()

        self.assertEqual(zones, {"UTC", "America/New_York"})
        fake_resources.files.assert_called_once_with("tzdata")
        root.joinpath.assert_called_once_with("zones")
        zones_entry.open.assert_called_once_with("r", encoding="utf-8")
        fake_resources.open_text.assert_not_called()

    def test_load_tzdata_prefers_files_over_open_binary(self):
        tz_entry = mock.Mock()
        tz_entry.open.return_value = io.BytesIO(b"TZif2")
        pkg = mock.Mock()
        pkg.joinpath.return_value = tz_entry

        fake_resources = mock.Mock(spec=["files", "open_binary"])
        fake_resources.files.return_value = pkg
        fake_resources.open_binary.side_effect = AssertionError(
            "open_binary should not be called"
        )

        with _patch_resources(fake_resources):
            with _common.load_tzdata("America/New_York") as fobj:
                magic = fobj.read(4)

        self.assertEqual(magic, b"TZif")
        fake_resources.files.assert_called_once_with("tzdata.zoneinfo.America")
        pkg.joinpath.assert_called_once_with("New_York")
        tz_entry.open.assert_called_once_with("rb")
        fake_resources.open_binary.assert_not_called()

    def test_fallback_when_files_unavailable(self):
        fake_resources = mock.Mock(spec=["open_text", "open_binary"])
        fake_resources.open_text.return_value = io.StringIO(
            "UTC\nEurope/Berlin\n"
        )
        fake_resources.open_binary.return_value = io.BytesIO(b"TZif2")

        with _patch_resources(fake_resources):
            with mock.patch.object(_tzpath, "TZPATH", ()):
                zones = _tzpath.available_timezones()
            with _common.load_tzdata("America/New_York") as fobj:
                magic = fobj.read(4)

        self.assertEqual(zones, {"UTC", "Europe/Berlin"})
        self.assertEqual(magic, b"TZif")
        fake_resources.open_text.assert_called_once_with("tzdata", "zones")
        fake_resources.open_binary.assert_called_once_with(
            "tzdata.zoneinfo.America", "New_York"
        )

    def test_missing_tzdata_raises_not_found(self):
        fake_resources = mock.Mock(spec=["files"])
        fake_resources.files.side_effect = ModuleNotFoundError(
            "No module named 'tzdata'"
        )

        with _patch_resources(fake_resources):
            with self.assertRaises(ZoneInfoNotFoundError):
                _common.load_tzdata("UTC")
            with mock.patch.object(_tzpath, "TZPATH", ()):
                self.assertEqual(_tzpath.available_timezones(), set())

    @unittest.skipIf(
        not HAS_TZDATA_PKG,
        "Skipping tzdata-specific tests: tzdata not installed",
    )
    def test_tzdata_no_deprecation_warning(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            with mock.patch.object(_tzpath, "TZPATH", ()):
                zones = _tzpath.available_timezones()
            with _common.load_tzdata("UTC") as fobj:
                magic = fobj.read(4)

        self.assertIn("UTC", zones)
        self.assertEqual(magic, b"TZif")
