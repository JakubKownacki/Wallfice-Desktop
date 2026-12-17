# Build and verify Wallfice for Windows x64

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

## Przygotowanie podpisanego kompletu 3.0.0

Zaktualizowana konfiguracja docs/signpath/installer.xml wymaga zatwierdzenia po stronie SignPath. Obejmuje pliki Windows i Offline. Full Offline jest kopią podpisanego Offline pod nazwą wymagającą modelu. Pliki aplikacji i deinstalatora przechodzą odrębne podpisywanie. Nie przechowuj tokenu w repozytorium.

Po potwierdzeniu praw do dystrybucji zestawu ustaw zmienną repozytorium WALLFICE_REDISTRIBUTION_COMMIT na pełny SHA zatwierdzonego kodu z main. Brak zgodności blokuje utworzenie archiwum z wagami. Ręczny przebieg windows.yml sprawdza trzy warianty na osobnych maszynach. Zadanie assemble porównuje pliki z sumami z prób Windows i składa komplet z pięcioma częściami Qwen. Nie przebudowuje instalatorów. Pobierz archiwum wraz z SHA256SUMS.txt i sprawdź na czystych Windows 10 i 11 x64. Powiąż dowody z SHA-256 tego manifestu zgodnie z publish-wallfice.yml. Po zmianie podpisu, pliku lub kodu powtórz proces.

Lokalne testy kontraktu uruchom poleceniem python -m unittest discover -s tests -p test_release_assembly.py. Używają małych danych i nie potwierdzają podpisu. Próbne pakowanie rzeczywistych niepodpisanych plików z b70c0f4 i modelu 2 497 281 120 B dało 15 zgodnych pozycji SHA-256. Ten wynik nie jest zgodą na publikację.
