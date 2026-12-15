# Build and verify Wallfice for Windows x64

[Release record](RELEASE.md) · [Contributing](../CONTRIBUTING.md) · [Signing procedure in Polish](WYDANIE.md)

## Wallfice 1.2.1 RC1 on release/final-candidate

Start with a clean checkout of `release/final-candidate` and use a separate test account. Keep the full Git history for the historical SBOM checks. Use the same toolchain steps as below and omit both beta-specific Git commands. Build from the project root. Every build verifies the pinned asset manifest, the staged resources and the extracted NSIS payload. See [the candidate guide](audit/PROCEDURA.md) for the isolated Linux tests, a synthetic schema v3 migration fixture and the separate checks that require Windows. Neither a cross-build nor the Windows Server runner certifies Windows 10 or Windows 11.

## Rebuild the public beta from source

Use a fresh Linux x86-64 build environment with Bash, Python 3.12 and venv, Git, curl, dpkg-deb and binutils. The automated build uses Ubuntu 24.04. Inspect the scripts and their download lists before running them. No signing credentials are required.

```bash
set -eu
git clone https://github.com/JakubKownacki/Wallfice-Desktop.git
cd Wallfice-Desktop
git switch --detach v1.2.1-beta.1
test "$(git rev-parse HEAD)" = 5e823ff4da7015f4de0b178521d9f836397385fb
python3 -m venv .venv
source .venv/bin/activate
source tools/installer-tools.sh
python -m pip install --only-binary=:all: --require-hashes -r tools/compiler.txt
export ZIG="$(python -c 'import ziglang, pathlib; print(pathlib.Path(ziglang.__file__).parent/"zig")')"
python tools/prepare.py
python tools/build.py
python scripts/windows/test_components.py -v
sha256sum out/web/components.json out/files/Wallfice-1.2.1-Windows-x64.exe
```

For current development, use a fresh clone of main and omit the checkout and commit check for the historical tag. Build in an empty output directory. The preparation step downloads large input archives. With a populated cache, `python tools/prepare.py --offline` reuses them. It does not turn the end-user installer into an offline installer.

## What the build checks

- [Build tools](../tools/installer-tools.sh) unpack pinned NSIS and 7-Zip archives after verifying the Debian package hashes. [Compiler requirements](../tools/compiler.txt) include Zig 0.14.1.
- [Preparation](../tools/prepare.py) validates package hashes and the Windows runtime. [Build](../tools/build.py) compiles the launcher, stages a reference installation and checks native imports.
- [Web packaging](../tools/websetup.py) maps required files to their original archives. The offline assembly test compares each reconstructed file against the reference installation. The NSIS executable is extracted and its contents compared against the web staging directory.
- [Windows CI](../.github/workflows/test-windows.yml) checks the candidate, installs it on a disposable Windows Server 2022 runner, verifies the downloaded files, exercises the application, launches the GUI and checks uninstallation. Development CI artifacts are temporary and unsigned. Use the [release page](https://github.com/JakubKownacki/Wallfice-Desktop/releases) for distribution.

Two independent builds can differ at the byte level. The generated sample spreadsheet carries creation metadata, for example. The hashes in the [release record](RELEASE.md) identify the exact published files. The project makes no claim of byte-for-byte reproducibility across environments.

## Review a change

[Quick checks](../CONTRIBUTING.md#quick-checks) run without installing the application. Review downloaded origins, changes to privileges and requests for data access. For the Windows integration test, use GitHub-hosted CI. The script installs and uninstalls software and expects a disposable user profile. The separate [signing workflow](../.github/workflows/windows.yml) requires provider approval and configuration. It never publishes an EXE automatically.
