# Python Standalone Builds for Android

Relocatable CPython for the Android command line. The distributions follow [python-build-standalone][pbs] (PBS) conventions for archive layout, filenames and `PYTHON.json` metadata. Android adaptations cover Bionic, shared library lookup and the command-line interpreter.

## Builds

Both builds target `aarch64-linux-android` (`arm64-v8a`). Choose by Android version and the [API floor](docs/technotes.md#the-android-api-policy).

| Build | Minimum Android | Source | uv catalog |
| --- | --- | --- | --- |
| `default` | 14 (API 34) | CPython source with an optional [CA fallback](docs/quirks.md#runtime-data-ca-certificates-and-time-zones) | `download-metadata.json` |
| `upstream` | 7.0 (API 24) | Official Python.org Android package with a CLI executable | `download-metadata-upstream.json` |

Both builds use Android's native linker and Bionic. Device testing covers Termux on 4 KiB pages. See [runtime contexts](docs/status.md#runtime-contexts) for other shells. The minimum API is a build target. Device coverage is recorded separately. See [support boundaries](docs/status.md#not-supported) for 16 KiB page-size devices, native wheels and embedding.

## Getting Started

With a native Android build of [uv](https://docs.astral.sh/uv/) and a writable home, use this example on Android 14 or newer. For a minimal shell, [prepare writable state](docs/running.md#writable-state) first. On Android 7–13, change `suffix=` to `suffix=-upstream` before running it.

```sh
channel=latest-release
suffix=
base=https://raw.githubusercontent.com/daylight-00/python-build-standalone-android
key=cpython-3.14-linux-aarch64-none
root="$HOME/.local/share/pbs-android/$channel/python$suffix"
uv python install --install-dir "$root" --no-bin "$key" \
  --python-downloads-json-url "$base/$channel/download-metadata$suffix.json"
py="$root/$key/bin/python3"
"$py" -c 'import sys, sysconfig; print(sys.version.split()[0], sysconfig.get_platform())'
```

The example keeps each build and channel in a separate directory and leaves your shell's `python3` unchanged. Use `"$py"` in the same shell to run the selected interpreter. Expect `android-34-arm64_v8a` for `default` or `android-24-arm64_v8a` for `upstream`.

- [Install from an archive](docs/running.md#directly) to run without uv.
- [Configure HTTPS and time zones](docs/running.md#ca-certificates-and-time-zones) for your environment.
- [Choose a channel](docs/running.md#channels). The default follows device-qualified releases. Opt into `edge` for the newest release, which may lack device verification.

## Documentation

[Running](docs/running.md) · [Building](docs/building.md) · [Android quirks](docs/quirks.md) · [Technical notes](docs/technotes.md) · [Archive format](docs/distributions.md) · [Project status](docs/status.md)

## License

Repository code is [MIT](LICENSE) with [documented exceptions](docs/distributions.md#licensing). Distributed components carry their own licenses.

[pbs]: https://github.com/astral-sh/python-build-standalone
