# Android Quirks

Where Bionic and Android differ from the POSIX host CPython expects, and what each build does about it. These are runtime properties of the distribution you unpack, not of the machine that built it.

## Runtime Data: CA Certificates and Time Zones

Both builds accept `SSL_CERT_FILE` and `SSL_CERT_DIR`. Use a trusted PEM bundle or an OpenSSL-compatible hashed directory. The stock Android certificate directories are not automatically imported. No credentials or trust anchors are added to the distribution for this purpose.

### Default build

[The native CA lookup adjustment](../config/source/openssl-ca-fallback.patch) changes only OpenSSL's default certificate file selection.

1. If either CA variable is set, OpenSSL handles the caller's settings. An empty or invalid override also suppresses the Termux fallback.
2. With neither variable set, the optional file is `/data/data/com.termux/files/usr/etc/tls/cert.pem`. It must be a readable regular file owned by the caller. The real and effective identities must match and the UID must be at least 10000.
3. Otherwise OpenSSL keeps its normal defaults. A shell without a CA bundle may have zero trusted roots. Certificate verification stays enabled.

The OpenSSL configuration directory stays at the upstream default. Root and the Android shell UID never select an app-private file implicitly. This policy applies to newly built archives. Earlier source builds, including tag `20261219`, set the whole OpenSSL directory to Termux's TLS directory.

### Upstream build

The official binaries retain their compiled defaults. Supply trust data explicitly when running under Termux or another shell. See [Running Distributions](running.md#ca-certificates-and-time-zones).

### Time zones

Both builds leave CPython's time zone search path unchanged. Android's merged time zone database has a different format. Use the `tzdata` package or set `PYTHONTZPATH` to an IANA zoneinfo tree.

## Android Adaptations

- **Interpreter** — the official package is embedding-oriented and ships no executable, so the project supplies the POSIX-equivalent `Programs/python.c` `Py_BytesMain` frontend: no loader bootstrap, no CA policy, no custom argument handling.
- **`DT_RUNPATH`** — every ELF object gets one relative entry, from its own directory to the install `lib` directory.
- **Preserved** — `DT_NEEDED`, SONAME, architecture, ELF kind, and the 16 KiB program-segment alignment contract.
- **Forbidden** — a project-required `LD_LIBRARY_PATH`, and bootstrap self-re-execution.
- **Shell wrappers** — `bin/pip*` and `bin/python3.x-config` locate their sibling interpreter relatively, because a generated console script bakes in the absolute interpreter path and the prefix must stay relocatable.
- **Documentation** — run `"$py" -m pydoc` with the [selected interpreter](running.md#with-uv). The source build's `pydoc3` script refers to a host-style path. IDLE requires Tk, which these builds omit.
- **Writable state** — a three-root model:

```
INSTALL_ROOT   immutable, relocatable
DATA_ROOT      independently updateable CA and time zone payloads
STATE_ROOT     caller-owned cache, temp, user-site, and venv state
```

## Decimal arithmetic

Both 3.15 builds use CPython’s pure Python `decimal` implementation. The Android dependency set provides no system libmpdec. The 3.14 builds include the native `_decimal` extension.
