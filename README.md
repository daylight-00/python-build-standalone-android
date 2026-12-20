# Python Standalone Builds for Android

Run CPython natively on Android from a relocatable directory. Both builds use Bionic and the Android linker, with no dependency on Termux libraries. The archives follow [python-build-standalone][pbs] conventions for layout, filenames and `PYTHON.json` metadata.

[Download a release][releases] · [Install without uv](docs/running.md#directly) · [Check device support](docs/status.md)

## Builds

Both builds target `aarch64-linux-android` (`arm64-v8a`) with 4 KiB pages. Choose a build by the device API level (`getprop ro.build.version.sdk`).

| Build | Minimum Android | Source | uv catalog |
| --- | --- | --- | --- |
| `default` | 16 (API 36) | CPython source with an optional [CA fallback](docs/quirks.md#runtime-data-ca-certificates-and-time-zones) | `download-metadata.json` |
| `upstream` | 7.0 (API 24) | Official Python.org Android package with a CLI executable | `download-metadata-upstream.json` |

The [minimum API](docs/technotes.md#the-android-api-policy) is a build target. Check the [device receipts](qualification/) for tested environments. See [runtime contexts](docs/status.md#runtime-contexts) for Termux, adb and root shells.

## Getting Started

With a native Android build of [uv](https://docs.astral.sh/uv/) and a writable home, use this example on Android 16 or newer. For a minimal shell, [prepare writable state](docs/running.md#writable-state) first. On Android 7–15, change `suffix=` to `suffix=-upstream` before running it.

```sh
channel=latest-release
suffix=
base=https://raw.githubusercontent.com/daylight-00/python-build-standalone-android
series=3.14
key=cpython-$series-linux-aarch64-none
root="$HOME/.local/share/pbs-android/$channel/python$suffix"
uv python install --install-dir "$root" --no-bin --upgrade "$key" \
  --python-downloads-json-url "$base/$channel/download-metadata$suffix.json" &&
  py="$root/$key/bin/python3" &&
  "$py" -c 'import sys, sysconfig; print(sys.version.split()[0], sysconfig.get_platform())'
```

Set `series=3.15` to install 3.15 alongside 3.14 once the selected channel publishes both. The example keeps each build and channel in a separate directory and leaves your shell's `python3` unchanged. Use `"$py"` in the same shell to run the selected interpreter. Expect `android-36-arm64_v8a` for `default` or `android-24-arm64_v8a` for `upstream`.

- [Switch builds or reinstall](docs/running.md#switching-builds-at-the-same-python-version) when the patch version stays the same.
- [Configure HTTPS and time zones](docs/running.md#ca-certificates-and-time-zones) for your environment.
- [Choose a channel](docs/running.md#channels). The default follows device-qualified releases. Opt into `edge` for the newest release, which may lack device verification.

## Documentation

[Running](docs/running.md) · [Building](docs/building.md) · [Android quirks](docs/quirks.md) · [Technical notes](docs/technotes.md) · [Archive format](docs/distributions.md) · [Project status](docs/status.md)

## License

Repository code is [MIT](LICENSE) with [documented exceptions](docs/distributions.md#licensing). Distributed components carry their own licenses.

[pbs]: https://github.com/astral-sh/python-build-standalone
[releases]: https://github.com/daylight-00/python-build-standalone-android/releases
