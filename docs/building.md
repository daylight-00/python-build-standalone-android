# Building

Build and validate archives on `linux-x86_64`, the [release host](technotes.md#toolchain). Run the device checks separately in the Android shell you want to qualify.

## What You Need

- **[uv](https://docs.astral.sh/uv/)** — manages the Python and the pinned dependencies; nothing else is installed globally.
- **Android NDK** — r30 LTS for `default` and r27d for `upstream`, both pinned in `config/toolchain.lock.json`; the build prints the `sdkmanager` line to install it if it cannot find one.
- **Resources** — roughly 4 GB of disk and an hour or two of CPU for a source build.
- **`upstream`** — reuses the official CPython binaries. It still needs the NDK to compile the command-line executable and inspect and strip native libraries.

## Building

```console
$ tag=$(date -u +%Y%m%d)
$ ./build.py --target aarch64-linux-android --tag "$tag"
$ ./build.py --target aarch64-linux-android:upstream --tag "$tag"
$ ./build.py --target aarch64-linux-android@3.15 --tag "$tag"
$ ./build.py --target aarch64-linux-android:upstream@3.15 --tag "$tag"
```

- **Name** — `triple` or `triple:build-option`; append `@3.15` to select Python 3.15. The default series is 3.14. `ci-targets.yaml` lists what exists, and `./ci-matrix.py` prints it.
- **Output** — three archives and a build receipt in `dist/`.
- **Receipt** — records the inputs, the toolchain, every mutation, and each archive's SHA-256; `check-qualification.py`, `generate-catalog.py`, and `release-notes.py` read it.
- **Intermediates** — in `build/`, emptied before each build so a result cannot depend on what was built before; the clone and download caches persist.

Upstream's `build.py` takes `--target-triple`, `--options` and `--python`. Here:

- **`--target`** — carries the build option, as `triple:build-option`, because `ci-targets.yaml` enumerates builds that way.
- **No `--python`** — the version is not an input; it comes from the input lock, which names it in its path and again in its contents.

## Checking What You Built

```console
$ ./validate-distribution.py dist/*.tar.zst dist/*.tar.gz
$ ./generate-catalog.py --all --tag "$tag"
```

- **Catalogs** — after all four builds finish, `--all` combines both Python series into each option’s catalog. Use `--target` for a single build in isolation.
- **Contract** — `validate-distribution.py` holds a finished archive to the `PYTHON.json` schema upstream's own reader enforces, the extension modules CPython says it built, the license texts against the manifest, and the member paths.
- **Where it runs** — CI runs it on every build; it works on a downloaded release archive too.
- **Reproducibility** — optionally run `just build-reproducible aarch64-linux-android "$tag"` to build twice and compare checksums. **This recipe removes `dist/` and `dist-second-build/` first.** Save any archives you want to keep.
- **Umask** — CI also runs the second build under a different umask; see [Reproducibility](distributions.md#reproducibility).

## Qualifying on a Device

CI has no Android runner, so the check that matters most happens out of band.

- **Procedure** — copy [`pythonbuild/qualify.py`](../pythonbuild/qualify.py) and the archives to a device and run the script with a Python that supports `tarfile.data_filter` (Python 3.12+ recommended); the exact commands for each build are in [`qualification/README.md`](../qualification/README.md).
- **Receipt** — binds its findings to the exact archive bytes; commit it under `qualification/<tag>/`.
- **Gate** — the release workflow refuses to publish unless a receipt covers every artifact by SHA-256, or the release is made [without one](technotes.md#releasing-without-one).
- **Coverage** — `check-qualification.py` answers whether a committed receipt covers what you just built.

## Checks

```console
$ ./check.py          # lint, formatting, types, tests
$ ./check.py --fix    # apply what ruff can apply
```

- **Configuration** — `ruff.toml` and `mypy.ini` decide what is checked, so no command line has to be kept in step with them.

## Following a New CPython Patch

```console
$ ./update-pins.py            # report
$ ./update-pins.py --write    # update both options independently for each series
```

- **Inputs** — each series uses one python.org version directory for both builds, and the dependency set is re-read from the new source, not carried over; see [Following Upstream](technotes.md#following-upstream).
- **Automation** — a weekly workflow does this and opens a pull request.

## The Flagship's API Floor

`ci-targets.yaml` declares it, and the rule it declares is measured rather than argued:

```console
$ ./resolve-api-level.py            # report what the rule selects
$ ./resolve-api-level.py --target aarch64-linux-android@3.14 --check
$ ./resolve-api-level.py --target aarch64-linux-android@3.15 --check
```

- **Method** — configures CPython at candidate levels and compares the generated `pyconfig.h`; needs the NDK and a build interpreter, and takes tens of minutes.
- **Not part of a build** — see [the API policy](technotes.md#the-android-api-policy).
- **CI** — runs it when the CPython or NDK pin changes, and weekly.

## Releasing

- **Manual and gated** — `workflow_dispatch` with an explicit tag and commit, the `release` environment, and `dry-run` defaulting to true; see [Release Model](technotes.md#release-model).
- **Exception** — [releasing unattended](technotes.md#releasing-unattended), off until opted into.
