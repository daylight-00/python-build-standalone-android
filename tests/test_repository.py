"""Agreement between the tables this repository keeps and what they describe.

These ran as Python embedded in the CI workflow, where nothing linted them and
nobody could run them without pushing. They are the same checks.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from pythonbuild.assemble import (
    _install_licenses,
    _normalize_host_paths,
    license_versions,
    stamp_versions,
)
from pythonbuild.cpython_source import curate_prefix
from pythonbuild.dependencies import file_prefix_map_override, ndk_override
from pythonbuild.targets import DEFAULT_BUILD_OPTION, get_build, load_builds
from pythonbuild.utils import read_json_object
from tests.support import ROOT


class CurationTest(unittest.TestCase):
    def test_discarded_bytecode_does_not_change_the_build_record(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            (source / "bin").mkdir(parents=True)
            (source / "bin/python3").touch()
            lib = source / "lib/python3.14"
            lib.mkdir(parents=True)
            (lib / "module.py").touch()
            clean = curate_prefix(source, root / "clean")
            (lib / "__pycache__").mkdir()
            (lib / "__pycache__/module.pyc").touch()
            cached = curate_prefix(source, root / "cached")
            self.assertEqual(clean, cached)
            self.assertFalse(list((root / "cached").rglob("__pycache__")))
            (lib / "unexpected.pyc").touch()
            with self.assertRaisesRegex(RuntimeError, "bytecode survived"):
                curate_prefix(source, root / "stray")


class BuildTableTest(unittest.TestCase):
    def setUp(self) -> None:
        self.builds = load_builds()

    def test_source_driver_override_records_the_original_ndk(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "android-env.sh"
            script.write_text("ndk_version=27.3.13750724\n")
            build = get_build("aarch64-linux-android@3.15")
            applied = ndk_override(build.ndk).apply(root)
            self.assertEqual(applied["was"], "ndk_version=27.3.13750724")
            self.assertEqual(script.read_text().strip(), f"ndk_version={build.ndk}")
            script.write_text("")
            with self.assertRaises(RuntimeError):
                ndk_override(build.ndk).apply(root)

    def test_symlinked_ndk_uses_one_canonical_debug_mapping(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "r30"
            real.mkdir()
            alias = root / "sdk-ndk"
            alias.symlink_to(real, target_is_directory=True)
            mapping = ((str(alias), "/ndk"),)
            self.assertEqual(
                file_prefix_map_override(mapping),
                file_prefix_map_override(((str(real), "/ndk"),)),
            )
            payload = root / "payload"
            payload.mkdir()
            flags = payload / "flags"
            flags.write_text(f"{alias}/bin {real}/lib")
            _normalize_host_paths(payload, mapping)
            self.assertEqual(flags.read_text(), "/ndk/bin /ndk/lib")
            (payload / "binary").write_bytes(b"\x7fELF\xff" + str(real).encode())
            with self.assertRaisesRegex(RuntimeError, "host directory"):
                _normalize_host_paths(payload, mapping)

    def test_the_table_declares_builds(self) -> None:
        self.assertTrue(self.builds)

    def test_every_build_agrees_with_its_input_lock(self) -> None:
        # Two places state the same floor. If they disagree, one was edited alone.
        for name, build in sorted(self.builds.items()):
            with self.subTest(build=name):
                lock = read_json_object(build.input_lock_path())
                self.assertEqual(get_build(name), build)
                self.assertEqual(
                    lock["python"]["version"].rsplit(".", 1)[0], build.series
                )
                tools = read_json_object(ROOT / "config/toolchain.lock.json")
                if build.from_upstream_prebuilt:
                    self.assertEqual(build.ndk, tools["upstream_ndk"]["revision"])
                    self.assertEqual(build.ndk, lock["producer"]["ndk"])
                else:
                    self.assertEqual(build.ndk, tools["ndk"]["revision"])
                    env = read_json_object(build.recipe_lock)["environment"]
                    self.assertEqual(build.ndk, env["ndk"])
                    self.assertEqual(build.android_api.level, env["ANDROID_API_LEVEL"])
                    self.assertEqual(
                        build.recipe_lock, ROOT / lock["build_flow"]["dependency_lock"]
                    )
                self.assertEqual(lock["target"]["android_api"], build.android_api.level)
                self.assertEqual(lock["target"]["triple"], build.triple)
                self.assertEqual(lock["target"]["build_option"], build.build_option)

    def test_every_input_lock_exists(self) -> None:
        for name, build in sorted(self.builds.items()):
            with self.subTest(build=name):
                self.assertTrue(build.input_lock_path().is_file(), build.input_lock)

    def test_exactly_one_build_is_the_flagship(self) -> None:
        flagships = [
            b for b in self.builds.values() if b.build_option == DEFAULT_BUILD_OPTION
        ]
        self.assertCountEqual([b.series for b in flagships], ["3.14", "3.15"])

    def test_the_flagship_carries_no_marker_and_the_others_do(self) -> None:
        for build in self.builds.values():
            with self.subTest(build=build.name):
                if build.build_option == DEFAULT_BUILD_OPTION:
                    self.assertEqual(build.name.split("@")[0], build.triple)
                    self.assertEqual(build.artifact_infix, build.triple)
                    self.assertEqual(build.metadata_build_options, "")
                else:
                    self.assertEqual(
                        build.name.split("@")[0], f"{build.triple}:{build.build_option}"
                    )
                    self.assertEqual(
                        build.artifact_infix, f"{build.triple}-{build.build_option}"
                    )
                    self.assertEqual(build.metadata_build_options, build.build_option)

    def test_build_options_matches_the_artifact_name_segment(self) -> None:
        # Upstream's invariant for PYTHON.json's build_options field.
        for build in self.builds.values():
            with self.subTest(build=build.name):
                stem = build.artifact_stem("3.14.6", "20260729")
                expected = build.metadata_build_options
                self.assertEqual(
                    stem.removeprefix(f"cpython-3.14.6+20260729-{build.triple}"),
                    f"-{expected}" if expected else "",
                )

    def test_each_build_has_its_own_catalog(self) -> None:
        # uv's key cannot tell two Android builds apart, so they must not share one.
        catalogs = [(build.series, build.uv_catalog) for build in self.builds.values()]
        self.assertEqual(len(catalogs), len(set(catalogs)))

    def test_an_unknown_build_names_the_known_ones(self) -> None:
        with self.assertRaises(KeyError) as caught:
            get_build("nonexistent")
        self.assertIn("known builds", str(caught.exception))


class LicenseManifestTest(unittest.TestCase):
    def test_mpdecimal_license_follows_the_installed_extension(self) -> None:
        for series, native in (("3.14", True), ("3.15", False)):
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                if native:
                    ext = root / f"lib/python{series}/lib-dynload/_decimal.cpython.so"
                    ext.parent.mkdir(parents=True)
                    ext.touch()
                record = _install_licenses(root, license_versions(series + ".1"))
                manifest = read_json_object(root / record["manifest"])
                self.assertEqual(
                    "mpdecimal" in {c["component"] for c in manifest["components"]},
                    native,
                )
                self.assertEqual(
                    (root / record["root"] / "LICENSE.mpdecimal.txt").exists(), native
                )

    def test_the_manifest_and_the_shipped_texts_agree(self) -> None:
        # The assembler enforces this too, but only after a full build.
        root = ROOT / "licenses"
        manifest = read_json_object(root / "components.json")
        declared = {c["file"] for c in manifest["components"] if c.get("file")}
        shipped = {p.name for p in root.glob("LICENSE.*.txt")}
        self.assertEqual(declared, shipped)

    def test_every_component_says_what_it_is_and_where_its_text_came_from(self) -> None:
        manifest = read_json_object(ROOT / "licenses" / "components.json")
        for component in manifest["components"]:
            with self.subTest(component=component.get("component")):
                self.assertTrue(component.get("component"))
                self.assertTrue(component.get("origin"))
                # Either an SPDX identifier, or a stated reason there is none:
                # sqlite and liblzma 5.4.6 are public domain, and Android's own
                # libraries are linked against rather than distributed.
                self.assertTrue(
                    component.get("spdx") or component.get("classification"),
                    "states neither an SPDX identifier nor why it has none",
                )
                # Present even when empty: three components carry their license
                # inside the payload or are only linked against, and the empty
                # value is how the manifest says so.
                self.assertIn("file", component)

    def test_no_two_components_claim_the_same_text(self) -> None:
        manifest = read_json_object(ROOT / "licenses" / "components.json")
        files = [c["file"] for c in manifest["components"] if c.get("file")]
        self.assertEqual(len(files), len(set(files)))


class LicenseVersionsTest(unittest.TestCase):
    """The manifest ships in every archive, so a stale version in it ships everywhere.

    CPython's version was once typed here and went stale in the pin bump that was
    meant to be the unattended case.
    """

    def test_the_real_manifest_and_the_real_locks_agree(self) -> None:
        source = read_json_object(ROOT / "licenses" / "components.json")
        versions = license_versions(
            read_json_object(get_build("aarch64-linux-android").input_lock_path())[
                "python"
            ]["version"]
        )
        stamped = stamp_versions(source, versions)
        shipped = {
            component["component"]: component.get("version")
            for component in stamped["components"]
        }
        for name, version in versions.items():
            with self.subTest(component=name):
                self.assertEqual(shipped[name], version)

    def test_a_pinned_component_takes_its_version_from_the_lock(self) -> None:
        stamped = stamp_versions(
            {"components": [{"component": "openssl"}]}, {"openssl": "3.5.7"}
        )
        self.assertEqual(
            stamped["components"], [{"component": "openssl", "version": "3.5.7"}]
        )

    def test_the_lock_names_xz_where_the_manifest_names_liblzma(self) -> None:
        self.assertIn("liblzma", license_versions("3.14.7"))
        self.assertNotIn("xz", license_versions("3.14.7"))

    def test_a_component_the_locks_do_not_pin_is_left_as_written(self) -> None:
        # mpdecimal is vendored in CPython's tree, so no lock states it.
        manifest = {
            "components": [
                {"component": "cpython"},
                {"component": "mpdecimal", "version": "2.5.1"},
            ]
        }
        stamped = stamp_versions(manifest, {"cpython": "3.14.7"})
        self.assertEqual(
            stamped["components"][1], {"component": "mpdecimal", "version": "2.5.1"}
        )

    def test_a_version_typed_for_a_pinned_component_is_refused(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "types a version for cpython"):
            stamp_versions(
                {"components": [{"component": "cpython", "version": "3.14.6"}]},
                {"cpython": "3.14.7"},
            )

    def test_a_pinned_component_with_no_entry_is_refused(self) -> None:
        with self.assertRaisesRegex(RuntimeError, r"no license entry: \['zstd'\]"):
            stamp_versions(
                {"components": [{"component": "cpython"}]},
                {"cpython": "3.14.7", "zstd": "1.5.7"},
            )

    def test_the_manifest_given_is_not_modified(self) -> None:
        manifest = {"components": [{"component": "cpython"}]}
        stamp_versions(manifest, {"cpython": "3.14.7"})
        self.assertEqual(manifest, {"components": [{"component": "cpython"}]})


if __name__ == "__main__":
    unittest.main()


class LockReferenceTest(unittest.TestCase):
    """A path a lock names has to exist.

    `build_flow.dependency_lock` named `android-deps-aarch64-linux-android.lock.json`
    for as long as it existed, and no such file ever did. Nothing read the field,
    so nothing noticed.
    """

    def test_every_path_a_lock_names_exists(self) -> None:
        for build in load_builds().values():
            lock = read_json_object(build.input_lock_path())
            for key, value in _paths_in(lock):
                with self.subTest(build=build.name, key=key):
                    self.assertTrue((ROOT / value).is_file(), f"{key} -> {value}")


def _paths_in(value: object, key: str = "$") -> list[tuple[str, str]]:
    """Every value that looks like a repository path this lock points at."""
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for name, child in value.items():
            found += _paths_in(child, f"{key}.{name}")
    elif (
        isinstance(value, str)
        and value.startswith("config/")
        and value.endswith(".json")
    ):
        found.append((key, value))
    return found
