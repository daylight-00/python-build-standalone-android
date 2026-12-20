# Project Status

## Qualification

- **Gate** — device-qualified publication needs a receipt covering every artifact by SHA-256, committed under `qualification/<tag>/`.
- **Evidence** — a receipt covers only the bytes it names, so this page describes what a release shipped, not the project in general.
- **Without a receipt** — allowed, so a new CPython need not wait for a device; see [Releasing Without One](technotes.md#releasing-without-one).
  - It is not device-qualified, and the top of its notes says what it stands on.
  - `latest-release` keeps pointing at the last device-qualified release, so the default catalog excludes it. The opt-in `edge` channel can include it ([Channels](running.md#channels)).
  - The scope below describes device-qualified releases; any other is what its own notes say.

## Builds

One triple, `aarch64-linux-android`, `arm64-v8a` only.

| Build Option | Minimum Android | Where the Minimum Comes From |
| --- | --- | --- |
| `upstream` | 7.0 (API 24) | inherited from the official Python.org package |
| *(none)* | 14 (API 34) | the last API level that changes the CPython build |

- **`upstream` is permanent** — a baseline, not a stepping stone: one build whose device coverage is upstream's responsibility, kept as long as the official package exists.
- **Neither minimum is chosen here** — either can move without a decision in this repository: upstream may raise its floor, or a future CPython may add a configure check for a higher-API function. See [the API policy](technotes.md#the-android-api-policy).
- **Floor changes** — the release notes call them out prominently.
- **A floor is not a validation** — a distribution compiled for API 24 is expected to run on Android 7, but that is a toolchain-contract property until a device says otherwise.

## Not Supported

Deliberate boundaries, not gaps waiting to be filled:

- **Android ABIs other than `arm64-v8a`** — no `armeabi-v7a`, no `x86_64`.
- **16 KiB page-size devices at runtime** — every ELF is built and checked for 16 KiB program-segment alignment, so distributions are statically compatible; running under a 16 KiB kernel is neither supported nor qualified.
- **General `multiprocessing`** — Android's process and IPC restrictions make the general case unsupportable; specific patterns may work and are not promised.
- **Portability or repair of user-built native wheels** — a wheel built on one device against this distribution is not promised to load on another; wheel repair is an external tool's responsibility.
- **APK and JNI packaging** — the distributions are a command-line runtime.
- **Build variants** — no PGO, LTO, BOLT, debug, free-threaded, or JIT build; one build option per provenance is the whole axis.
- **Detached symbols or a separate debug distribution** — the stripped flavor drops them; nothing republishes them.
- **A bundled cross-build NDK, SDK, or sysroot** — the build resolves a pinned NDK and says how to install it; it does not carry one.

## Runtime Contexts

The runtime targets native Android shells with an executable installation directory and writable [state](running.md#writable-state). Neither build links against Termux libraries.

- **Termux** — device-tested on arm64. The source build can use the owning app's [CA bundle](quirks.md#runtime-data-ca-certificates-and-time-zones).
- **Other app UIDs, adb shell and root** — provide your own writable directories and trusted CA data. A clean shell under an app UID still has that app's permissions. It cannot establish that the same build ran as the Android shell UID or root.
- **Evidence** — check the device context in the receipt for the particular release. A recorded API level alone says nothing about shell privileges.

## Reporting

- **Problems** — the [issue tracker][issues]; state the build option, release tag, archive flavor, Android version, and runtime context.
- **Security** — [`SECURITY.md`](../SECURITY.md), which also says who owns which surface.

[issues]: https://github.com/daylight-00/python-build-standalone-android/issues
