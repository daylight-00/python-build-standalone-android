"""A CPython bump must move the exact archive each recipe will extract."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from pythonbuild.dependencies import RECIPE_LOCK, verified_source_override
from pythonbuild.upstream import Component
from pythonbuild.utils import read_json_object
from tests.support import load_script

pins = load_script("update-pins")


class RecipePinTest(unittest.TestCase):
    def test_every_checked_in_source_matches_its_version(self) -> None:
        for entry in read_json_object(RECIPE_LOCK)["components"]:
            component = Component(entry["name"], entry["version"], entry["build"])
            with self.subTest(name=component.name):
                source = entry["source"]
                self.assertIn(
                    {key: source[key] for key in ("filename", "url")},
                    component.sources(),
                )

    def test_reordering_preserves_overrides_and_only_changed_sources_are_fetched(
        self,
    ) -> None:
        old = Component("openssl", "3.5.7", "0")
        new = Component("openssl", "3.5.10", "0")
        xz = Component("xz", "5.4.6", "2")
        unchanged = {**xz.sources()[0], "sha256": "old", "size_bytes": 10}
        lock = {
            "components": [
                {"name": old.name, "source": old.sources()[0], "custom_option": "keep"},
                {"name": xz.name, "source": unchanged},
            ]
        }
        archive = pins.Fetched(
            **new.sources()[0], size_bytes=20, sha256="new", path=Path()
        )
        with (
            patch.object(pins, "read_json_object", return_value=lock),
            patch.object(pins, "fetch", return_value=archive) as fetch,
        ):
            updated = pins.updated_recipe_lock([xz, new], "3.14.11", Path())
        fetch.assert_called_once_with(new.sources()[0], Path())
        ssl, other = updated["components"]
        self.assertEqual(ssl["source"], archive.spec())
        self.assertEqual(ssl["custom_option"], "keep")
        self.assertEqual(ssl["version"], new.version)
        self.assertEqual(other["source"], unchanged)
        self.assertEqual(other["build"], xz.build)

    def test_recipe_set_changes_stop_before_fetching(self) -> None:
        with (
            patch.object(pins, "fetch") as fetch,
            self.assertRaisesRegex(RuntimeError, "dependency set changed"),
        ):
            pins.updated_recipe_lock([Component("new", "1", "0")], "3.14.11", Path())
        fetch.assert_not_called()

    def test_sqlite_tries_an_earlier_year_only_for_missing_files(self) -> None:
        sqlite = Component("sqlite", "3.53.4", "0")
        first, second = sqlite.sources()[:2]
        self.assertEqual(first["filename"], "sqlite-autoconf-3530400.tar.gz")
        archive = pins.Fetched(**second, size_bytes=20, sha256="new", path=Path())
        for status in (404, 503):
            error = HTTPError(first["url"], status, "failure", Message(), None)
            with (
                self.subTest(status=status),
                patch.object(pins, "fetch", side_effect=[error, archive]) as fetch,
            ):
                if status == 404:
                    self.assertEqual(
                        pins.dependency_source(sqlite, {}, Path()), archive.spec()
                    )
                    fetch.assert_called_with(second, Path())
                else:
                    with self.assertRaises(HTTPError):
                        pins.dependency_source(sqlite, {}, Path())
                    fetch.assert_called_once_with(first, Path())

    def test_recipe_refuses_an_unverified_filename_even_if_it_is_cached(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "xz/build.sh"
            script.parent.mkdir()
            script.write_text(
                "set -eu\nfail() { exit 1; }\nsrc_filename=xz-2.tar.gz\n"
                "wget -c https://example.org/$src_filename\n"
            )
            (root / "xz-2.tar.gz").touch()
            verified_source_override("xz").apply(root)
            self.assertNotIn("wget", script.read_text())
            for version, status in [(1, 1), (2, 0)]:
                result = subprocess.run(
                    ["bash", script],
                    cwd=root,
                    env={"PBSA_SOURCE_FILENAME": f"xz-{version}.tar.gz"},
                )
                self.assertEqual(result.returncode, status)
