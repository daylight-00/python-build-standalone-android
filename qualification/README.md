# Device Qualification Receipts

CI has no Android runner, so the check that matters most happens on a device and its result is committed here.

```
qualification/<tag>/cpython-<version>-<triple>[-<build option>].json
```

- **Gate** — the release workflow refuses to publish a build unless a receipt here covers every artifact in the release by SHA-256, or the release is made [without one](../docs/technotes.md#releasing-without-one) and says so.
- **Binding** — a receipt is evidence only for the bytes it names.
- **Lookup** — the gate finds a receipt by the artifact it records having run against, not by filename, so a receipt cannot claim a build by being named after one. The name mirrors the artifact stem, minus the tag the directory carries.
- **Unreleased candidates** — a tag here may hold receipts for bytes that were never released. They stay valid for whatever tag those bytes are published under; the tag is not inside the archive.

## Producing One

1. Build the release candidate for both build options in each Python series.
2. Copy [`pythonbuild/qualify.py`](../pythonbuild/qualify.py) and the archives to the device. The script uses the standard library only. Python 3.12 or newer is recommended for `tarfile.data_filter`. The repository root `qualify.py` is a symlink, so copy the linked file itself.
3. Run it once per build in the target shell with a writable `TMPDIR`. The archive named first is the one executed; use the flavor the uv catalog points at. The rest are bound by hash.

```console
$ ./build.py --target aarch64-linux-android --tag <tag>
$ ./build.py --target aarch64-linux-android:upstream --tag <tag>
$ ./build.py --target aarch64-linux-android@3.15 --tag <tag>
$ ./build.py --target aarch64-linux-android:upstream@3.15 --tag <tag>
```

```console
$ python3 qualify.py \
    cpython-<version>+<tag>-aarch64-linux-android-install_only_stripped.tar.gz \
    --also-binds \
        cpython-<version>+<tag>-aarch64-linux-android-full.tar.zst \
        cpython-<version>+<tag>-aarch64-linux-android-install_only.tar.gz \
    --expected-api 36 --ca-fallback /data/data/com.termux/files/usr/etc/tls/cert.pem \
    -o cpython-<version>-aarch64-linux-android.json

$ python3 qualify.py \
    cpython-<version>+<tag>-aarch64-linux-android-upstream-install_only_stripped.tar.gz \
    --also-binds \
        cpython-<version>+<tag>-aarch64-linux-android-upstream-full.tar.zst \
        cpython-<version>+<tag>-aarch64-linux-android-upstream-install_only.tar.gz \
    --expected-api 24 \
    -o cpython-<version>-aarch64-linux-android-upstream.json
```

- **Flagship** — pass the optional file declared in `ci-targets.yaml`. The probe requires it to load only when the caller owns it and can read it. The separate `--builtin-runtime-data` flag explicitly requires a nonempty default trust store.
- **Baseline** — uses an externally supplied CA bundle, so it is not asked.

Commit the receipts under the release tag, then check them from the repository:

```console
$ ./check-qualification.py --target aarch64-linux-android --tag <tag>
$ ./check-qualification.py --target aarch64-linux-android:upstream --tag <tag>
$ ./check-qualification.py --target aarch64-linux-android@3.15 --tag <tag>
$ ./check-qualification.py --target aarch64-linux-android:upstream@3.15 --tag <tag>
```

## What It Checks

The device and the release gate evaluate the same probe results. The gate also compares the runtime version with the release filenames. A saved pass cannot override a failed child process, a broken relocated prefix or a venv pointing at the wrong base interpreter.

| Check | What a failure would mean |
| --- | --- |
| interpreter identity | wrong version, ABI, or platform for this build |
| extension modules | a module `configure` said it built is missing or will not import |
| `dlopen` of shared libraries | the relative `RUNPATH` does not resolve |
| subprocess | the interpreter cannot re-exec itself |
| relocation | the prefix stops working when moved |
| `pip` | the bundled pip surface is broken |
| `venv` | virtual environments cannot be created from the prefix |
| runtime data | an external override failed, an eligible fallback did not load, or a declared time zone path failed |

- **Runtime data** — both builds test explicit file and directory settings offline. The probe uses pip’s vendored CA file only as a test fixture. Missing default CAs are acceptable outside the fallback context.
- **Environment** — no `LD_LIBRARY_PATH`, so the relative `RUNPATH` does the work alone. The probe retains basic shell settings such as `PATH` and `HOME`, redirects temporary and cache files, and clears inherited CA and time zone overrides.
