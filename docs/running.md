# Running Distributions

## Choosing a Build

Use an `arm64-v8a` device with a 4 KiB page size. In Termux, `getprop ro.build.version.sdk` prints the device API level. See [Project Status](status.md) for the supported runtime contexts.

| Device API | Recommended build | Filename marker | uv catalog |
| --- | --- | --- | --- |
| 34 and up | `default` (built from source) | none | `download-metadata.json` |
| 24–33 | `upstream` (Python.org binaries) | `-upstream` | `download-metadata-upstream.json` |

The baseline also runs on newer Android versions. The [API policy](technotes.md#the-android-api-policy) explains the minimums. The [performance measurements](technotes.md#why-a-source-build-is-worth-having) compare the builds.

## With uv

Follow the [Termux quick start](../README.md#getting-started) to install CPython 3.14 and set `py` to the selected executable. The key `cpython-3.14-linux-aarch64-none` matches uv's platform detection. The installed interpreter reports Android. To check its ABI, run

```sh
"$py" -c 'import sysconfig; print(sysconfig.get_config_var("SOABI"))'
```

For CPython 3.14 the expected result is `cpython-314-aarch64-linux-android`. To update an existing installation to a newer patch, add `--upgrade` to `uv python install`. To pin a patch, use the exact key from the selected catalog in place of the minor-version key.

### Switching builds at the same Python version

Both builds share a uv key. The quick start separates their installation directories. Change `suffix` or `channel` and rerun the block to select a different installation.

If you reuse one directory, changing the URL alone can leave the previous build installed. Add `--reinstall` to `uv python install` to replace it. Environments linked to that installation may pick up the replacement. Check `sysconfig.get_platform()` with the selected executable afterwards.

## Channels

| Branch | Follows |
| --- | --- |
| `latest-release` | Newest device-qualified release |
| `edge` | Newest release, including [releases without device verification](technotes.md#releasing-without-one) |

Set `channel=edge` in the quick start to opt in. Both branches publish the same catalog filenames. Each advances only to a newer eligible date tag. Automation can read the [default channel pointer][pointer] or the [edge pointer][edge].

## Obtaining a Distribution

Each build on the [releases page][releases] has three archive flavors.

| Flavor | Format | Contents |
| --- | --- | --- |
| `install_only_stripped` | `.tar.gz` | Runtime with native debug symbols removed, used by uv |
| `install_only` | `.tar.gz` | Runtime as assembled |
| `full` | `.tar.zst` | Runtime under `python/install/`, plus `python/PYTHON.json` and build records |

## Directly

Download one install-only archive and the same release's `SHA256SUMS` into an empty directory under your Termux home. Run the following there. The checksum command skips files you did not download.

```sh
sha256sum --check --ignore-missing SHA256SUMS &&
  tar -xzf cpython-*-install_only*.tar.gz &&
  py="$PWD/python/bin/python3" &&
  "$py" -c 'import sys, sysconfig; print(sys.version.split()[0], sysconfig.get_platform())'
```

Move the entire `python/` directory together and update `py` after moving it. Relative `RUNPATH` entries let the interpreter load its libraries without setting `LD_LIBRARY_PATH`. For archive validation on the build host, see [Checking What You Built](building.md#checking-what-you-built).

## Writable State

Keep caches, temporary files and virtual environments outside the prefix. To give this shell a dedicated writable state directory, run

```sh
state="$HOME/.local/state/pbs-android"
export TMPDIR="$state/tmp"
export XDG_CACHE_HOME="$state/cache"
export PYTHONPYCACHEPREFIX="$state/pycache"
export PYTHONNOUSERSITE=1
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME" "$PYTHONPYCACHEPREFIX"
```

## CA Certificates and Time Zones

The default build reads Termux's CA bundle. For `upstream` in Termux, point OpenSSL at the same file before making HTTPS requests. If the file is missing, install the Termux `ca-certificates` package first.

```sh
export SSL_CERT_FILE="$PREFIX/etc/tls/cert.pem"
```

Outside Termux, set `SSL_CERT_FILE` to a trusted PEM bundle supplied by your environment. Neither build ships a time zone database. In a writable project directory, use the `py` variable set by either installation method to create a virtual environment and install the standard `tzdata` wheel.

```sh
"$py" -m venv .venv
.venv/bin/python -m pip install tzdata
.venv/bin/python -c 'import ssl, zoneinfo; print(ssl.create_default_context().cert_store_stats(), zoneinfo.ZoneInfo("Asia/Seoul"))'
```

Expect a positive `x509_ca` count and `Asia/Seoul`. For offline use, install the wheel from a local file or set `PYTHONTZPATH` to an absolute directory containing an IANA zoneinfo tree. See [Android Quirks](quirks.md#runtime-data-ca-certificates-and-time-zones) for the defaults.

[releases]: https://github.com/daylight-00/python-build-standalone-android/releases
[pointer]: https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/latest-release/latest-release.json
[edge]: https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/edge/latest-release.json
