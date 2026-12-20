"""The release gate.

Everything here is a reason a release must not go out. The gate is the only
check that a distribution actually runs, because CI has no Android runner, so
each way it can be fooled is worth a test of its own.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from pythonbuild.qualification import (
    QualificationError,
    find_receipt,
    previous_qualified_tag,
    receipt_path,
    shipped_api_levels,
    verify,
)
from tests.support import make_build

# Real artifact names: the gate reads the build and version a receipt covers out
# of the artifact it ran against, so a fixture with an invented name would be
# testing a shape this project never publishes.
VERSION = "3.14.6"
TAG = "20260729"
STEM = f"cpython-{VERSION}+{TAG}-aarch64-linux-android"


def named(
    flavor: str, digest: str, infix: str = "aarch64-linux-android"
) -> dict[str, str]:
    suffix = "tar.zst" if flavor == "full" else "tar.gz"
    return {
        "filename": f"cpython-{VERSION}+{TAG}-{infix}-{flavor}.{suffix}",
        "sha256": digest * 64,
    }


FULL = named("full", "a")
INSTALL_ONLY = named("install_only", "b")
STRIPPED = named("install_only_stripped", "c")
ARTIFACTS = {
    "full": FULL,
    "install_only": INSTALL_ONLY,
    "install_only_stripped": STRIPPED,
}


def receipt(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "receipt_kind": "android-device-qualification",
        "verdict": {"pass": True, "failures": []},
        "executed_artifact": dict(STRIPPED),
        "bound_artifacts": [dict(FULL), dict(INSTALL_ONLY)],
        "device": {
            "model": "a device",
            "android_release": "14",
            "api_level": 34,
            "abi": "arm64-v8a",
            "context": "termux",
            "uid": 10042,
            "page_size": 4096,
        },
        "checks": {
            "extensions": {
                "pass": True,
                "source": "sysconfigdata",
                "expected": ["_socket", "_ssl", "time"],
                "count": 3,
                "builtin": ["time"],
                "unavailable": {"readline": "missing"},
                "failures": {},
            },
            "identity": {
                "android_api_level": 34,
                "version": "3.14.6",
                "soabi": "cpython-314-aarch64-linux-android",
                "multiarch": "aarch64-linux-android",
                "platform": "android-34-arm64_v8a",
            },
            "runtime_data": {
                "pass": True,
                "ca_certificate_count": 119,
                "ca_file_override": True,
                "ca_dir_selected": True,
                "ca_dir_suppresses_file": True,
                "openssl_cafile": "/etc/tls/cert.pem",
                "openssl_cafile_present": True,
                "tzpath_configured": "/usr/share/zoneinfo",
                "tzpath_present": [],
                "zones": {},
            },
        },
    }
    checks = document["checks"]
    identity = checks["identity"]
    identity.update(
        {
            "pass": True,
            "prefix": "/python",
            "base_prefix": "/python",
            "paths_within_prefix": True,
        }
    )
    checks.update(
        {
            "relocated_identity": dict(
                identity, prefix="/new/python", base_prefix="/new/python"
            ),
            "venv_identity": dict(identity, prefix="/venv", paths_within_prefix=False),
            "subprocess": {"pass": True, "returncode": 0, "stdout": "/python"},
            "dlopen": {"pass": True, "libpython.so": "pass"},
            "ld_library_path_required": {"pass": True},
            "pip": {"pass": True},
            "venv": {"pass": True},
        }
    )
    document.update(overrides)
    return document


class GateTest(unittest.TestCase):
    def check(
        self,
        document: dict[str, Any] | None,
        *,
        build_option: str = "default",
        api_level: int = 34,
        runtime_data: dict[str, Any] | None = None,
        artifacts: dict[str, dict[str, str]] | None = None,
        tag: str = TAG,
    ) -> dict[str, Any]:
        build = make_build(build_option, api_level=api_level, runtime_data=runtime_data)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            if document is not None:
                directory = root / tag
                directory.mkdir(parents=True)
                path = directory / f"cpython-{VERSION}-{build.artifact_infix}.json"
                path.write_text(json.dumps(document), encoding="utf-8")
            return verify(build, tag, artifacts or ARTIFACTS, root=root)

    def refuses(self, message: str, **kwargs: Any) -> None:
        with self.assertRaises(QualificationError) as caught:
            self.check(**kwargs)
        self.assertIn(message, str(caught.exception))

    def test_a_complete_receipt_passes(self) -> None:
        result = self.check(receipt())
        self.assertEqual(result["artifacts_covered"], 3)
        self.assertEqual(result["executed_artifact"], STRIPPED["filename"])
        self.assertEqual(result["device"]["abi"], "arm64-v8a")

    def test_recheck_evidence_even_when_the_saved_verdict_passed(self) -> None:
        for probe, changes, failure in (
            ("subprocess", {"returncode": 1}, "subprocess"),
            ("subprocess", {"stdout": "/other"}, "subprocess"),
            ("venv_identity", {"pass": False}, "venv_identity"),
            ("venv_identity", {"base_prefix": "/other"}, "venv-prefix"),
            (
                "relocated_identity",
                {"paths_within_prefix": False},
                "paths-outside-prefix",
            ),
            ("identity", {"version": "3.13.0"}, "version-mismatch"),
            ("identity", {"soabi": "wrong"}, "abi-mismatch"),
            ("identity", {"platform": "linux-aarch64"}, "platform-mismatch"),
            ("extensions", {"count": 0, "expected": []}, "extension-count"),
            ("extensions", {"count": 2}, "extension-count"),
            ("dlopen", {"libpython.so": "missing"}, "dlopen"),
        ):
            with self.subTest(probe=probe, changes=changes):
                document = receipt()
                document["checks"][probe].update(changes)
                self.refuses(failure, document=document)

    def test_missing_probe_is_not_a_pass(self) -> None:
        for probe in ("venv_identity", "pip", "subprocess", "ld_library_path_required"):
            with self.subTest(probe=probe):
                document = receipt()
                del document["checks"][probe]
                self.refuses(probe, document=document)

    def test_an_empty_library_probe_proves_nothing(self) -> None:
        document = receipt()
        document["checks"]["dlopen"] = {"pass": True}
        self.refuses("dlopen", document=document)

    def test_no_receipt_at_all(self) -> None:
        self.refuses("no device qualification receipt", document=None)

    def test_some_other_kind_of_json(self) -> None:
        self.refuses(
            "not a device qualification receipt", document=receipt(receipt_kind="other")
        )

    def test_the_device_reported_failure(self) -> None:
        self.refuses(
            "records a failed qualification",
            document=receipt(verdict={"pass": False, "failures": ["dlopen"]}),
        )

    def test_an_artifact_the_receipt_does_not_name(self) -> None:
        # The reason receipts cannot be carried forward: a rebuild changes bytes.
        rebuilt = {**ARTIFACTS, "full": {**FULL, "sha256": "d" * 64}}
        self.refuses(
            "does not cover every artifact", document=receipt(), artifacts=rebuilt
        )

    def test_the_receipt_ran_against_something_not_in_this_release(self) -> None:
        stray = {**named("full", "e"), "sha256": "e" * 64}
        self.refuses(
            "which is not in this release",
            document=receipt(
                executed_artifact=stray, bound_artifacts=list(ARTIFACTS.values())
            ),
        )

    def test_an_abi_this_project_does_not_release_for(self) -> None:
        document = receipt()
        document["device"]["abi"] = "x86_64"
        self.refuses("an ABI this project does not release for", document=document)

    def test_the_interpreter_disagrees_with_the_declared_floor(self) -> None:
        self.refuses("but", document=receipt(), api_level=35)

    def test_a_receipt_from_before_the_derived_module_check(self) -> None:
        # The old probe imported whatever was in lib-dynload and reported a count,
        # which cannot show that a module stopped being built.
        document = receipt()
        document["checks"]["extensions"] = {"pass": True, "count": 68, "failures": {}}
        self.refuses("predates the derived module check", document=document)

    def test_a_module_cpython_built_that_will_not_import(self) -> None:
        document = receipt()
        document["checks"]["extensions"]["failures"] = {
            "_ssl": "ImportError: dlopen failed"
        }
        self.refuses("could not import", document=document)

    def test_the_modules_it_did_check_are_reported(self) -> None:
        result = self.check(receipt())
        self.assertEqual(result["modules"]["expected"], 3)
        self.assertEqual(result["modules"]["builtin"], 1)
        self.assertEqual(result["modules"]["source"], "sysconfigdata")

    def test_a_receipt_from_before_the_runtime_data_probe(self) -> None:
        document = receipt()
        del document["checks"]["runtime_data"]
        self.refuses("predates the runtime-data probe", document=document)

    def test_ca_fallback_requires_both_eligibility_and_actual_selection(self) -> None:
        path = "/app/cert.pem"
        config = {"mechanism": "external", "ca_fallback": path}
        for eligible, selected, count, passes in (
            (True, True, 113, True),
            (False, False, 0, True),
            (True, False, 0, False),
            (False, True, 113, False),
            (True, True, 0, False),
        ):
            with self.subTest(eligible=eligible, selected=selected, count=count):
                document = receipt()
                document["checks"]["runtime_data"].update(
                    fallback_path=path,
                    fallback_available=eligible,
                    openssl_cafile=path if selected else "/usr/local/ssl/cert.pem",
                    ca_certificate_count=count,
                )
                if passes:
                    self.check(document, runtime_data=config)
                else:
                    self.refuses("ca-fallback", document=document, runtime_data=config)
        self.refuses("ca-fallback-selection", document=receipt(), runtime_data=config)

    def test_root_and_shell_cannot_claim_an_implicit_app_bundle(self) -> None:
        config = {"ca_fallback": "/etc/tls/cert.pem"}
        for uid in (0, 2000):
            with self.subTest(uid=uid):
                document = receipt()
                document["device"]["uid"] = uid
                observed = document["checks"]["runtime_data"]
                observed.update(
                    fallback_path=config["ca_fallback"], fallback_available=True
                )
                self.refuses("invalid UID", document=document, runtime_data=config)
                observed.update(
                    fallback_available=False,
                    openssl_cafile="/usr/local/ssl/cert.pem",
                    ca_certificate_count=0,
                )
                self.check(document, runtime_data=config)

    def test_explicit_ca_settings_are_checked_even_without_default_cas(self) -> None:
        for field in ("ca_file_override", "ca_dir_selected", "ca_dir_suppresses_file"):
            with self.subTest(field=field):
                document = receipt()
                observed = document["checks"]["runtime_data"]
                observed["ca_certificate_count"] = 0
                observed[field] = False
                self.refuses(field, document=document)
                del observed[field]
                self.refuses(field, document=document)

    def test_a_build_that_compiles_a_trust_store_in_must_resolve_it(self) -> None:
        document = receipt()
        document["checks"]["runtime_data"]["ca_certificate_count"] = 0
        document["checks"]["runtime_data"]["openssl_cafile_present"] = False
        self.refuses(
            "must resolve with nothing",
            document=document,
            runtime_data={"mechanism": "build-default", "openssldir": "/etc/tls"},
        )

    def test_external_ca_bundle_is_optional(self) -> None:
        # The same finding is not a fault for `upstream`: it compiles nothing in,
        # so an empty trust store is what its documentation says to expect.
        document = receipt()
        document["checks"]["runtime_data"]["ca_certificate_count"] = 0
        for probe in ("identity", "relocated_identity", "venv_identity"):
            document["checks"][probe].update(
                android_api_level=24, platform="android-24-arm64_v8a"
            )
        upstream = {
            "full": named("full", "a", "aarch64-linux-android-upstream"),
            "install_only": named(
                "install_only", "b", "aarch64-linux-android-upstream"
            ),
            "install_only_stripped": named(
                "install_only_stripped", "c", "aarch64-linux-android-upstream"
            ),
        }
        document["executed_artifact"] = dict(upstream["install_only_stripped"])
        document["bound_artifacts"] = [
            dict(upstream["full"]),
            dict(upstream["install_only"]),
        ]
        result = self.check(
            document,
            build_option="upstream",
            api_level=24,
            runtime_data={"mechanism": "external"},
            artifacts=upstream,
        )
        self.assertEqual(result["runtime_data"]["ca_certificate_count"], 0)

    def test_a_build_that_compiles_a_tzpath_in_must_resolve_zones(self) -> None:
        document = receipt()
        document["checks"]["runtime_data"]["zones"] = {
            "Asia/Seoul": "ZoneInfoNotFoundError"
        }
        self.refuses(
            "time zones did not resolve",
            document=document,
            runtime_data={
                "mechanism": "build-default",
                "tzpath": "/usr/share/zoneinfo",
            },
        )


class HistoryTest(unittest.TestCase):
    """The per-tag floor history the release notes read."""

    def write(
        self, root: Path, tag: str, infix: str, level: int, passed: bool = True
    ) -> None:
        directory = root / tag
        directory.mkdir(parents=True, exist_ok=True)
        document = receipt()
        document["verdict"] = {"pass": passed, "failures": []}
        document["checks"]["identity"]["android_api_level"] = level
        document["executed_artifact"] = dict(named("install_only_stripped", "c", infix))
        (directory / f"cpython-{VERSION}-{infix}.json").write_text(
            json.dumps(document), encoding="utf-8"
        )

    def test_levels_are_read_per_build(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "20260728", "aarch64-linux-android", 34)
            self.write(root, "20260728", "aarch64-linux-android-upstream", 24)
            self.assertEqual(
                shipped_api_levels("20260728", root=root),
                {"aarch64-linux-android": 34, "aarch64-linux-android-upstream": 24},
            )

    def test_floor_history_keeps_the_series_separate(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "20260728", "aarch64-linux-android", 34)
            first = next((root / "20260728").glob("*.json"))
            (first.parent / "other.json").write_text(
                first.read_text()
                .replace(VERSION, "3.15.3")
                .replace('"android_api_level": 34', '"android_api_level": 36')
            )
            self.assertEqual(
                shipped_api_levels("20260728", root=root),
                {"aarch64-linux-android": 34, "aarch64-linux-android@3.15": 36},
            )

    def test_a_failed_receipt_is_not_history(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "20260728", "aarch64-linux-android", 34, passed=False)
            self.assertEqual(shipped_api_levels("20260728", root=root), {})

    def test_an_absent_tag_has_no_levels(self) -> None:
        with TemporaryDirectory() as tmp:
            self.assertEqual(shipped_api_levels("19700101", root=Path(tmp)), {})

    def test_the_previous_tag_is_the_newest_earlier_one(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for tag in ("20260101", "20260728", "20260729"):
                self.write(root, tag, "aarch64-linux-android", 34)
            self.assertEqual(previous_qualified_tag("20260729", root=root), "20260728")
            self.assertEqual(previous_qualified_tag("20260728", root=root), "20260101")
            self.assertIsNone(previous_qualified_tag("20260101", root=root))

    def test_a_tag_with_only_failed_receipts_is_skipped(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, "20260101", "aarch64-linux-android", 34)
            self.write(root, "20260728", "aarch64-linux-android", 34, passed=False)
            self.assertEqual(previous_qualified_tag("20260729", root=root), "20260101")


if __name__ == "__main__":
    unittest.main()


class DiscoveryTest(unittest.TestCase):
    """A receipt is found by what it covers, not by what it is called."""

    def write(self, directory: Path, name: str, document: dict[str, Any]) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / name
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def test_a_receipt_is_found_under_any_filename(self) -> None:
        build = make_build()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root / TAG, "anything-at-all.json", receipt())
            found = find_receipt(build, TAG, VERSION, root)
        self.assertIsNotNone(found)

    def test_a_receipt_for_another_version_is_not_used(self) -> None:
        # The collision the version exists to prevent: same build option, other
        # series, same tag.
        build = make_build()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(
                root / TAG, f"cpython-{VERSION}-aarch64-linux-android.json", receipt()
            )
            self.assertIsNone(find_receipt(build, TAG, "3.15.0", root))

    def test_a_receipt_for_another_build_option_is_not_used(self) -> None:
        build = make_build("upstream")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root / TAG, "flagship.json", receipt())
            self.assertIsNone(find_receipt(build, TAG, VERSION, root))

    def test_the_canonical_name_says_the_version_and_the_build(self) -> None:
        path = receipt_path(make_build(), TAG, VERSION, Path("qualification"))
        self.assertEqual(
            path.as_posix(),
            f"qualification/{TAG}/cpython-{VERSION}-aarch64-linux-android.json",
        )

    def test_a_file_that_is_not_a_receipt_is_ignored(self) -> None:
        build = make_build()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root / TAG, "notes.json", {"hello": "world"})
            self.assertIsNone(find_receipt(build, TAG, VERSION, root))
