# Running Distributions

## Obtaining a Distribution

Releases are published on the [releases page][releases]. Each build carries three archive flavors:

| Flavor | Format | Contents |
| --- | --- | --- |
| `install_only_stripped` | `.tar.gz` | the runtime prefix, native debug symbols removed |
| `install_only` | `.tar.gz` | the runtime prefix as assembled |
| `full` | `.tar.zst` | the runtime prefix plus `PYTHON.json` and the build records |

- **Most consumers** — `install_only_stripped`; take `full` for the metadata, the retained upstream input, or the mutation and audit records.
- **Machines** — the `latest-release` branch publishes the newest device-qualified release at `https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/latest-release/latest-release.json`.
- **Validation** — `./validate-distribution.py <archive>` holds an archive to the distribution contract, with no build needed; see [Checking What You Built](building.md#checking-what-you-built).

## Choosing a Build

Both are `arm64-v8a`:

| Build Option | Minimum Android | Notes |
| --- | --- | --- |
| `upstream` | 7.0 (API 24) | widest device coverage; the permanent baseline |
| *(none)* | 14 (API 34) | the flagship: faster, and uses Termux's CA bundle by default |

- **Minimums** — [the API policy](technotes.md#the-android-api-policy) explains why each is what it is.
- **Speed** — [why a source build is worth having](technotes.md#why-a-source-build-is-worth-having) gives the measured difference.

## With uv

Each build option publishes its own catalog, because uv's key format cannot tell two Android builds apart:

```console
$ uv python install cpython-<version>-linux-aarch64-none \
    --python-downloads-json-url \
    https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/latest-release/download-metadata.json
```

- **Catalogs** — `download-metadata.json` is the flagship; `download-metadata-upstream.json` is the baseline.
- **Resolves to** — the newest device-qualified release.
- **Not device-qualified** — a release published without a receipt is left out, so `uv python install` never lands on bytes no device ran; see [Releasing Without One](technotes.md#releasing-without-one).
- **Other ways to set it** — `UV_PYTHON_DOWNLOADS_JSON_URL`, or the `python-downloads-json-url` key in `uv.toml`.
- **Identity** — the catalog says `linux` because uv has no Android key; the installed interpreter reports its real identity:

```console
$ python -c "import sysconfig; print(sysconfig.get_config_var('SOABI'))"
cpython-314-aarch64-linux-android
$ python -c "import sysconfig; print(sysconfig.get_platform())"
android-<api>-arm64_v8a
```

### Switching builds at the same Python version

Both builds share one uv key. Changing the catalog URL alone leaves an existing installation in place. To replace it, add `--reinstall` to the install command above and select the other catalog. This also applies when changing channels at the same Python version. Environments linked to that installation may pick up the replacement.

To keep both builds, set a different `UV_PYTHON_INSTALL_DIR` for each and use `--no-bin`. Check the selected interpreter directly:

```sh
python3 -c 'import sysconfig; print(sysconfig.get_platform())'
```

The current flagship reports `android-34-arm64_v8a` and the baseline reports `android-24-arm64_v8a`.

## Channels

Two branches carry the catalogs, under the same file names:

| Branch | Follows | Use when |
| --- | --- | --- |
| `latest-release` | the newest device-qualified release | you want only what a device ran |
| `edge` | the newest release of any kind | you want the newest CPython and accept that no device may have run it |

- **Switching** — replace `latest-release` with `edge` in the catalog URL.
- **Ordering** — each channel advances only to a newer eligible date tag.
- **Marking** — GitHub shows a release that is not device-qualified as Pre-release, and its notes open with what it stands on.

```console
$ uv python install cpython-<version>-linux-aarch64-none \
    --python-downloads-json-url \
    https://raw.githubusercontent.com/daylight-00/python-build-standalone-android/edge/download-metadata.json
```

## Directly

```console
$ tar -xzf cpython-<version>+<tag>-aarch64-linux-android-upstream-install_only.tar.gz
$ ./python/bin/python3 -V
```

- **Relocatable** — move the prefix anywhere and it keeps working.
- **No loader setup** — every shared object carries a relative `RUNPATH`, so no `LD_LIBRARY_PATH` is needed and nothing re-executes itself at startup.

## Writable State

The prefix is immutable. Point the interpreter at writable locations you own; without a writable `TMPDIR` it fails closed rather than falling back to a host-private directory:

```sh
export TMPDIR="$STATE/tmp"
export XDG_CACHE_HOME="$STATE/cache"
export PYTHONPYCACHEPREFIX="$STATE/pycache"
export PYTHONNOUSERSITE=1
```

## CA Certificates and Time Zones

The flagship reads Termux's CA bundle by default. For `upstream` in Termux, point OpenSSL at the same file before making HTTPS requests. If the file is missing, install the Termux `ca-certificates` package first.

```sh
export SSL_CERT_FILE="$PREFIX/etc/tls/cert.pem"
```

Outside Termux, set `SSL_CERT_FILE` to a trusted PEM bundle supplied by your environment. Neither build ships a time zone database. Install the standard `tzdata` wheel into the environment that needs it. Run this from a writable directory with the chosen interpreter:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install tzdata
.venv/bin/python -c 'import ssl, zoneinfo; print(ssl.create_default_context().cert_store_stats(), zoneinfo.ZoneInfo("Asia/Seoul"))'
```

For an offline environment, install the wheel from a local file or set `PYTHONTZPATH` to an absolute directory containing an IANA zoneinfo tree. See [Android Quirks](quirks.md#runtime-data-ca-certificates-and-time-zones) for the defaults.

[releases]: https://github.com/daylight-00/python-build-standalone-android/releases
