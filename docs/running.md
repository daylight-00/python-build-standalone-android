# Running Distributions

## Choosing a Build

Use an `arm64-v8a` device with a 4 KiB page size. On Android, `getprop ro.build.version.sdk` prints the device API level. See [Project Status](status.md) for the supported runtime contexts.

| Device API | Recommended build | Filename marker | uv catalog |
| --- | --- | --- | --- |
| 36 and up | `default` (built from source) | none | `download-metadata.json` |
| 24–35 | `upstream` (Python.org binaries) | `-upstream` | `download-metadata-upstream.json` |

The baseline also runs on newer Android versions. The [API policy](technotes.md#the-android-api-policy) explains the minimums. The [performance measurements](technotes.md#why-a-source-build-is-worth-having) compare the builds.

## With uv

Follow the [uv quick start](../README.md#getting-started) to install CPython 3.14 or 3.15 and set `py` to the selected executable. The key `cpython-3.14-linux-aarch64-none` matches uv's platform detection. The installed interpreter reports Android. To check its ABI, run

```sh
"$py" -c 'import sysconfig; print(sysconfig.get_config_var("SOABI"))'
```

Expect `cpython-314-aarch64-linux-android` on 3.14 and `cpython-315-aarch64-linux-android` on 3.15. The quick start uses `--upgrade` to pick up newer patches in the selected channel. To pin both the patch and the build, use the tag-specific commands on the [release page][releases].

### Switching builds at the same Python version

Both builds share a uv key. The quick start separates their installation directories. Change `suffix` or `channel` and rerun the block to select a different installation.

For a rebuild of the same Python version, replace `--upgrade` with `--reinstall` in the quick start. This also applies if you reuse one directory across builds. Changing the catalog alone can leave the previous installation in place. Environments linked to that installation may pick up the replacement. Check `sysconfig.get_platform()` with the selected executable afterwards.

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

Download **one** install-only archive and the same release's `SHA256SUMS` into an empty directory on a filesystem where the current UID can execute programs. Run the following there. The checksum and filename must match one line in the manifest before extraction.

```sh
archive=$(echo cpython-*-install_only*.tar.gz)
test -f "$archive" &&
  digest=$(sha256sum "$archive") &&
  grep -Fx "$digest" SHA256SUMS &&
  tar -xzf "$archive" &&
  py="$PWD/python/bin/python3" &&
  "$py" -c 'import sys, sysconfig; print(sys.version.split()[0], sysconfig.get_platform())'
```

Move the entire `python/` directory together and update `py` after moving it. Relative `RUNPATH` entries let the interpreter load its libraries without setting `LD_LIBRARY_PATH`. For archive validation on the build host, see [Checking What You Built](building.md#checking-what-you-built).

## Writable State

Use a private, writable directory owned by the current user. In a minimal shell without a usable `HOME`, set it first. For example, in `adb shell` use `export HOME="$(mktemp -d /data/local/tmp/pbs.XXXXXXXX)"` for a temporary session. Keep caches and virtual environments outside the runtime prefix.

```sh
state="$HOME/.local/state/pbs-android"
export TMPDIR="$state/tmp"
export XDG_CACHE_HOME="$state/cache"
export PYTHONPYCACHEPREFIX="$state/pycache"
export PYTHONNOUSERSITE=1
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME" "$PYTHONPYCACHEPREFIX"
```

## CA Certificates and Time Zones

For either build, set `SSL_CERT_FILE` to an absolute path to a trusted PEM bundle or `SSL_CERT_DIR` to an OpenSSL hashed directory. Explicit settings take priority. A directory may load certificates lazily. Test access to the service you need.

In Termux, new source builds use the app's readable CA bundle as a fallback when neither variable is set. To select it explicitly, including with `upstream`, run the following **inside Termux** with its `ca-certificates` package installed.

```sh
export SSL_CERT_FILE="$PREFIX/etc/tls/cert.pem"
```

In adb or root shells, use a trusted bundle under your own control. See [CA lookup and earlier releases](quirks.md#runtime-data-ca-certificates-and-time-zones).

Neither build ships a time zone database. In a writable project directory, use the `py` variable set by either installation method to create a virtual environment and install the standard `tzdata` wheel.

```sh
"$py" -m venv .venv
.venv/bin/python -m pip install tzdata
.venv/bin/python -c 'import ssl, zoneinfo; print(ssl.create_default_context().cert_store_stats(), zoneinfo.ZoneInfo("Asia/Seoul"))'
```

With a valid PEM bundle, expect a positive `x509_ca` count and `Asia/Seoul`. For offline use, install the wheel from a local file or set `PYTHONTZPATH` to an absolute directory containing an IANA zoneinfo tree. See [Android Quirks](quirks.md#runtime-data-ca-certificates-and-time-zones) for the defaults.

[releases]: https://github.com/daylight-00/python-build-standalone-android/releases
[pointer]: https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/latest-release/latest-release.json
[edge]: https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/edge/latest-release.json
