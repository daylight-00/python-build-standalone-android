#!/usr/bin/env -S uv run
"""Generate the uv download-metadata catalog for a built target.

    ./generate-catalog.py --all --tag 20261220
    ./generate-catalog.py --target aarch64-linux-android:upstream --tag 20260727

Reads the build receipt produced by ``build.py`` and writes the catalog uv
consumes through ``--python-downloads-json-url``. Each build option gets its own
catalog, because uv's key format cannot tell two Android builds apart.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from pythonbuild.catalog import (
    CATALOG_FLAVOR,
    build_catalog,
    latest_release,
    merge_catalog,
)
from pythonbuild.targets import get_build, load_builds
from pythonbuild.utils import read_json_object, write_json

DEFAULT_REPOSITORY = "daylight-00/python-build-standalone-android"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--target", help="triple[:option][@series]")
    group.add_argument(
        "--all",
        action="store_true",
        help="collect all release builds into one catalog per build option",
    )
    parser.add_argument("--tag", required=True)
    parser.add_argument("--dist-dir", default="dist", type=Path)
    parser.add_argument("--output-dir", default="dist", type=Path)
    parser.add_argument("--repository", default=DEFAULT_REPOSITORY)
    parser.add_argument(
        "--merge-into",
        type=Path,
        help="existing catalog to merge this release into, keeping older versions",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.all and args.merge_into:
        raise SystemExit("--merge-into requires a single --target")
    builds = list(load_builds().values()) if args.all else [get_build(args.target)]
    catalogs: dict[str, dict[str, Any]] = {}
    for build in builds:
        pattern = (
            f"cpython-{build.series}.*+{args.tag}-{build.artifact_infix}.build.json"
        )
        receipts = sorted(args.dist_dir.rglob(pattern))
        if len(receipts) != 1:
            print(
                f"expected one receipt for {pattern}, found {receipts}", file=sys.stderr
            )
            return 2
        flavors = read_json_object(receipts[0])["flavors"]
        artifact = flavors[CATALOG_FLAVOR]["artifact"]
        version = flavors["full"]["python_version"]
        if (
            version.rsplit(".", 1)[0] != build.series
            or artifact["filename"]
            != f"{build.artifact_stem(version, args.tag)}-{CATALOG_FLAVOR}.tar.gz"
        ):
            raise ValueError(f"unexpected catalog artifact for {build.name}")
        entry = build_catalog(
            build,
            python_version=version,
            tag=args.tag,
            filename=artifact["filename"],
            sha256=artifact["sha256"],
            repository=args.repository,
        )
        catalog = catalogs.setdefault(build.uv_catalog, {})
        if catalog.keys() & entry.keys():
            raise ValueError(f"duplicate catalog key for {build.name}")
        catalog.update(entry)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, catalog in catalogs.items():
        if args.merge_into and args.merge_into.is_file():
            catalog = merge_catalog(read_json_object(args.merge_into), catalog)
        write_json(args.output_dir / name, catalog)
        print(f"wrote {name} with {len(catalog)} entries")
    write_json(
        args.output_dir / "latest-release.json",
        latest_release(args.repository, args.tag),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
