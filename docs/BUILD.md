# Build and verify Wallfice for Windows x64

## Windows test build 3.0.0.10

Use a fresh checkout and the pinned tools in [validate-3001.yml](../.github/workflows/validate-3001.yml). Run `python -B tools/prepare.py` and then `python -B tools/build_desktop.py` with the workflow environment. The build recompiles the launcher, uses current sources, regenerates examples and offline help and verifies every packaged file against the staged tree. The vendor manifest remains locked. A change to a dependency requires a fresh lock review. The output folder is `candidate/`. The ZIP, web installer, USB preparation executable and offline carrier are unsigned test files. The carrier needs nine matching model parts. Do not mix builds or use the preview scripts below to build the current tree.

## Public preview 3.0.0 RC7

Use the RC7 checkout and the environment preparation steps in the RC2 section through the USB tests. Download the [RC4 portable base](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.4/Wallfice-3.0.0-RC4-Windows-x64.zip) outside the checkout. The build verifies its SHA-256, preserves the runtime and updates the Python application sources.

    python -B tools/preview_rc7.py ../Wallfice-3.0.0-RC4-Windows-x64.zip ../rc7-output

The output directory must be new. The build checks the vendor manifest and compares unpacked installer files with the staged files. Published digests refer to the CI build. Local installer timestamps may differ.

## Historical preview 3.0.0 RC4

Check out the RC4 tag on Linux x86_64. Run the environment and resource preparation commands in the RC2 section through `test_usb_download.py`. Save the [RC4 portable ZIP](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.4/Wallfice-3.0.0-RC4-Windows-x64.zip) beside the checkout. The installer builder verifies SHA-256 `b1c3307c7d2568772ddf44d0bef69c0e7946373ced14df08b4258afbe0f5bb5d` before extracting anything.

    python tools/preview_rc4.py ../Wallfice-3.0.0-RC4-Windows-x64.zip ../rc4-output

To prepare that ZIP from the previous release, download the RC3 archive linked below and the pypdf 7.4.2 wheel listed in `tools/pypi.json`. Use a new output file. The script checks both input hashes, replaces pypdf, removes the two ImageMath modules and the type stub, then checks the locked runtime. ZIP compression may differ by zlib version.

    python tools/security_rc4.py ../Wallfice-3.0.0-Praca-Windows-x64.zip ../pypdf-7.4.2-py3-none-any.whl ../Wallfice-3.0.0-RC4-Windows-x64.zip

The [Windows workflow](../.github/workflows/verify-3.yml) checks the released installers against the [hashes](../releases/SHA256SUMS.txt) for the corresponding tag. The USB wizard uses the RC4 installer and the original nine model parts from RC1. Use the appropriate checkout for earlier versions.

## Historical preview 3.0.0 RC3

Use a clean RC3 checkout and the [published portable archive](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.3/Wallfice-3.0.0-Praca-Windows-x64.zip). Its SHA-256 is `33f188fdbc8c0b572cd70eb432c425064ce638aecccae67788cca58b24ea358c`. The Windows runtime and launcher were retained from RC2. The [workspace packager](../scripts/windows/package_workspace.py) replaces Python sources and includes the multi-file guide. Regenerating a ZIP changes timestamps. Rebuild the installers from the published ZIP to match the pinned input.

Follow the environment and preparation commands below through `test_usb_download.py`, then run this command in place of the RC2 packaging step.

```bash
python tools/preview_rc3.py ../Wallfice-3.0.0-Praca-Windows-x64.zip ../rc3-output
```

The [RC3 installer checks](../.github/workflows/verify-3.yml) use the [release checksums](../releases/SHA256SUMS.txt). The USB wizard uses the RC3 carrier and the nine original model files hosted in RC1. Keep the release assets together with their original checksums.

## Historical preview 3.0.0 RC2

The application version is 3.0.0. The release tag is [v3.0.0-rc.2](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.2). The native Windows test harness on main includes a [subsequent change](https://github.com/JakubKownacki/Wallfice-Desktop/commit/3446d71e8f19935c3c68cbe155c416f0a4619a51). The published binaries are unchanged.

Use a clean checkout of the RC2 tag, Linux x86_64, Python 3.12 with venv, curl, dpkg-deb and sha256sum. The packaging step reuses the exact [portable ZIP](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v3.0.0-rc.2/Wallfice-3.0.0-9-ulepszen-Windows-x64.zip), including its Windows runtime and launcher. Save the original ZIP beside the checkout. The output directory must be new. Run these commands from the repository root.

```bash
set -eu
python3 -m venv ../rc2-env
. ../rc2-env/bin/activate
python -m pip install --only-binary=:all: --require-hashes -r tools/compiler.txt
export PYTHONPATH="$PWD/src:$PWD"
. tools/installer-tools.sh
python tools/prepare.py --graphics-only
python scripts/windows/demo_data.py
python scripts/review/resources.py
python scripts/windows/test_usb_download.py
python tools/preview_rc2.py ../Wallfice-3.0.0-9-ulepszen-Windows-x64.zip ../rc2-output
```

The preparation step restores 160 images from tools/graphics.zip. The demo data generator recreates the sample resources checked against the portable distribution. It writes into the checkout. Use a disposable working directory.

[The packager](../tools/preview_rc2.py) checks the ZIP, component manifest, application sources, icons and licences. It builds and extracts the web installer, offline installer and USB wizard. Compare extracted content because binary timestamps may differ. The wizard uses fixed release URLs. A newly built carrier with a different hash needs its own hosted URL, manifest, wizard and verification.

The [USB manifest](../releases/usb-3.0.0.json) combines the RC2 installer with nine unchanged model files hosted under RC1. Keep all ten assets available. Check the [published hashes](../releases/SHA256SUMS.txt) and run [the Windows verification workflow](../.github/workflows/verify-3.yml) against the published assets. See [release evidence](RELEASE.md) for limitations.

## Earlier review tools

The following procedures document separate review packages, development builds and signing. For the published RC2 files use the steps above.

## Review kit with speech packs

The local review uses an existing verified x64 offline runtime. It is unsigned. Use Python 3.12 with the build dependencies, 7-Zip, Zig 0.14.1 (set ZIG to the executable) and NSIS. The speech lock is tracked in tools/media-lock.json. The script checks the SHA-256 of the carrier, the combined Qwen model, each pack and the original payload. It replaces the application sources, notices and setup verifier before building the EXE. The files are extracted again and compared. The executable must be tested unchanged on the target systems.

Audit or prepare the website for the exported build with these commands.

```bash
python tools/usb_candidate.py /absolute/path/to/USB
python tools/media_models.py /absolute/path/to/USB
python tools/hosting.py /absolute/path/to/USB /absolute/path/to/new-output
```

To produce a separate rebuild, place the five Qwen and four speech parts in a new directory and run the following command.

```bash
python tools/usb_candidate.py /absolute/path/to/nine-parts --carrier /absolute/path/to/Wallfice-Instaluj.exe
```

Use the review EXE or the previous offline carrier matching ff315b87dc2d7aae218c687ef2043fbad3c52409ef47aea9f2c9b10f50d16a19. Keep the two sets separate. The website ZIP contains static resources and a manifest. Add the ten matching files under htdocs/wallfice before testing downloads. Signing or rebuilding changes the binary and requires a new manifest, site and test pass. The original model packs and Windows runtime are outside Git. Their presence is required for these steps.

The application source comes from the current tree. The local USB build scripts are separate from the historical CI targets below. The automated publish workflow is still blocked pending evidence and does not publish this local set. [Test scope](Raport.md)

## Historical build and CI procedure

Use a fresh checkout of the [tested source](https://github.com/JakubKownacki/Wallfice-Desktop/commit/8febd3ffbd8acb8dd3b6810edab8e848a19a4f1f) with full Git history. The [build and Windows tests](../.github/workflows/test-windows.yml) specify the pinned tools, platform and environment. In an isolated Ubuntu 24.04 worker with binutils, Python 3.12 and venv, set RUNNER_TEMP to a private, empty absolute directory. Use a fresh shell in the project root.

```bash
set -eu
source tools/installer-tools.sh
python3 -m venv "$RUNNER_TEMP/build"
source "$RUNNER_TEMP/build/bin/activate"
python -m pip install --only-binary=:all: --require-hashes -r tools/compiler.txt
export ZIG="$(python -c 'import ziglang, pathlib; print(pathlib.Path(ziglang.__file__).parent/"zig")')"
python tools/prepare.py
python tools/build.py
python scripts/windows/test_components.py
python tools/offline.py
mkdir -p "$RUNNER_TEMP/inventory"
python scripts/review/candidate_inventory.py out/files "$RUNNER_TEMP/inventory"
(cd out/files && sha256sum --check SHA256SUMS.txt)
```

The build machine needs internet access to obtain dependencies. To prepare the optional Full kit, run `python tools/offline.py --model /absolute/path/to/Qwen3-4B-Instruct-2507-Q4_K_M.gguf` after the previous steps. Check the files in out/full, including licenses. The model must match the pinned size and hash. Never add weights, runtime caches or executables to Git.

A new build needs its own tests. The recorded installer checksums only identify the [original CI artifact](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49657766838). Publication requires the release evidence in the manual workflow and verified signed bytes. Prior release instructions follow.

[Release record](RELEASE.md) · [Contributing](../CONTRIBUTING.md) · [Signing procedure in Polish](WYDANIE.md)

## What the build checks

- [Build tools](../tools/installer-tools.sh) unpack pinned NSIS and 7-Zip archives after verifying the Debian package hashes. [Compiler requirements](../tools/compiler.txt) include Zig 0.14.1.
- [Preparation](../tools/prepare.py) validates package hashes and the Windows runtime. [Build](../tools/build.py) compiles the launcher, stages a reference installation and checks native imports.
- [Web packaging](../tools/websetup.py) maps required files to their original archives. The offline assembly test compares each reconstructed file against the reference installation. The NSIS executable is extracted and its contents compared against the web staging directory.
- [Windows CI](../.github/workflows/test-windows.yml) checks the candidate, installs it on a disposable Windows Server 2022 runner, verifies the downloaded files, exercises the application, launches the GUI and checks uninstallation. Development CI artifacts are temporary and unsigned. Use the [release page](https://github.com/JakubKownacki/Wallfice-Desktop/releases) for distribution.

Two independent builds can differ at the byte level. The generated sample spreadsheet carries creation metadata, for example. The hashes in the [release record](RELEASE.md) identify the exact published files. The project makes no claim of byte-for-byte reproducibility across environments.

## Review a change

[Quick checks](../CONTRIBUTING.md#quick-checks) run without installing the application. Review downloaded origins, changes to privileges and requests for data access. For the Windows integration test, use GitHub-hosted CI. The script installs and uninstalls software and expects a disposable user profile. The separate [signing workflow](../.github/workflows/windows.yml) requires provider approval and configuration. It never publishes an EXE automatically.

## Przygotowanie podpisanego kompletu 3.0.0

Zaktualizowana konfiguracja docs/signpath/installer.xml wymaga zatwierdzenia po stronie SignPath. Obejmuje pliki Windows i Offline. Full Offline jest kopią podpisanego Offline pod nazwą wymagającą modelu. Pliki aplikacji i deinstalatora przechodzą odrębne podpisywanie. Nie przechowuj tokenu w repozytorium.

Po potwierdzeniu praw do dystrybucji zestawu ustaw zmienną repozytorium WALLFICE_REDISTRIBUTION_COMMIT na pełny SHA zatwierdzonego kodu z main. Brak zgodności blokuje utworzenie archiwum z wagami. Ręczny przebieg windows.yml sprawdza trzy warianty na osobnych maszynach. Zadanie assemble porównuje pliki z sumami z prób Windows i składa komplet z pięcioma częściami Qwen. Nie przebudowuje instalatorów. Pobierz archiwum wraz z SHA256SUMS.txt i sprawdź na czystych Windows 10 i 11 x64. Powiąż dowody z SHA-256 tego manifestu zgodnie z publish-wallfice.yml. Po zmianie podpisu, pliku lub kodu powtórz proces.

Lokalne testy kontraktu uruchom poleceniem python -m unittest discover -s tests -p test_release_assembly.py. Używają małych danych i nie potwierdzają podpisu. Próbne pakowanie rzeczywistych niepodpisanych plików z b70c0f4 i modelu 2 497 281 120 B dało 15 zgodnych pozycji SHA-256. Ten wynik nie jest zgodą na publikację.
