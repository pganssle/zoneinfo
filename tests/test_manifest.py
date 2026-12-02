import fnmatch
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "MANIFEST.in"


def _manifest_includes(manifest_path, target_relpath):
    """Return True if MANIFEST.in directives include ``target_relpath``."""
    target = pathlib.PurePosixPath(target_relpath)
    included = False

    for raw_line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        cmd, *args = line.split()

        if cmd == "include":
            if any(fnmatch.fnmatch(target.as_posix(), pat) for pat in args):
                included = True
        elif cmd == "recursive-include":
            dir_parts = pathlib.PurePosixPath(args[0].rstrip("/")).parts
            if target.parts[: len(dir_parts)] == dir_parts and any(
                fnmatch.fnmatch(target.name, pat) for pat in args[1:]
            ):
                included = True
        elif cmd == "graft":
            dir_parts = pathlib.PurePosixPath(args[0].rstrip("/")).parts
            if target.parts[: len(dir_parts)] == dir_parts:
                included = True
        elif cmd == "prune":
            dir_parts = pathlib.PurePosixPath(args[0].rstrip("/")).parts
            if target.parts[: len(dir_parts)] == dir_parts:
                included = False

    return included


class ManifestTest(unittest.TestCase):
    def test_zoneinfo_data_json_included_in_manifest(self):
        relpath = "tests/data/zoneinfo_data.json"
        self.assertTrue((REPO_ROOT / relpath).is_file())
        self.assertTrue(
            _manifest_includes(MANIFEST_PATH, relpath),
            f"{relpath} is missing from MANIFEST.in",
        )

    def test_manifest_directives(self):
        self.assertTrue(
            _manifest_includes(MANIFEST_PATH, "tests/test_zoneinfo.py")
        )
        self.assertTrue(
            _manifest_includes(
                MANIFEST_PATH, ".github/workflows/python-tests.yml"
            )
        )
        self.assertFalse(
            _manifest_includes(MANIFEST_PATH, "docs/_build/index.rst")
        )
