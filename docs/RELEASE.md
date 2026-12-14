# Wallfice 1.2.1 beta 1 · Windows release record

**Unsigned prerelease** · 14 December 2026 · Windows 10 and 11 x64 · Polish interface

Wallfice is a desktop application for editing documents, reviewing PDF files, managing correspondence and generating bilingual subtitles. Users can test it with two included recordings without connecting a mailbox or using personal documents.

[Release and download](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1) · [Privacy](PRIVACY.en.md) · [Code signing policy](../README.md#code-signing-policy) · [Build guide](BUILD.md)

## Published files

| Evidence | Record |
| --- | --- |
| Source for this exact release | [5e823ff4da7015f4de0b178521d9f836397385fb](https://github.com/JakubKownacki/Wallfice-Desktop/tree/5e823ff4da7015f4de0b178521d9f836397385fb) |
| Build and staging checks | [Linux build log](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49289351153/job/151652376632) |
| Test of this EXE | [Windows Server 2022](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49289351153/job/151654010858) |
| Publication | [Release job](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49290124645) |
| Hashes | [Installer, manifest and checksums file](../releases/v1.2.1-beta.1.sha256) |
| Tag and asset metadata | [Read-only verification](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/release-1.2.1-beta.1.yml) |
| Source license | [GNU GPL version 3 only](../LICENSE) for Wallfice code, with [separate notices](Zaleznosci.md) for third-party inputs |

The publication job selected the tested GitHub Actions artifact and checked both file hashes before upload. The current workflow checks the Git tag and all three server-side asset digests using read-only permissions. It does not download the installer or generate user activity. The original beta remains unsigned.

## Verify the installer without running it

In PowerShell, from the folder containing the downloaded file, run the following command.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Wallfice-1.2.1-Windows-x64.exe
```

Expected SHA-256 for the 23,099,224-byte EXE

```text
8d2a180848d53bebc567f4ca2ab4e8b7e829c1caa3c19c86e8904ad632eb6f76
```

A different result means you should stop. A matching result establishes file integrity relative to this record. Windows publisher trust requires a separate signature. Keep protection enabled and respect managed-device rules.

## What was tested

The beta build reconstructed 3,206 staged files and checked 527 installer payload files. The Windows job exercised document editing, presentations, spreadsheet calculations, PDF handling, local PL/EN subtitles, backup and restore, and the opening of the main window. The uninstaller removed the app and preserved the test profile.

This was a hosted Windows Server 2022 run. Windows 11 Smart App Control, managed-device acceptance, real mailbox synchronization, every Windows configuration and independent user adoption were outside its scope. The [current test suite](https://github.com/JakubKownacki/Wallfice-Desktop/actions/workflows/test-windows.yml) evolves independently of this historical record.

## Distribution and dependencies

The per-user installer includes the Wallfice sources, native launcher, documentation, resources and embedded Python runtime. It fetches 28 Windows Python packages, llama.cpp, one speech model and two translation packages over HTTPS. The [download manifest](https://github.com/JakubKownacki/Wallfice-Desktop/releases/download/v1.2.1-beta.1/components.json) records the package URLs and SHA-256 hashes, archive members and the 2,679 installed files supplied by these downloads. See the [downloader source at the release tag](https://github.com/JakubKownacki/Wallfice-Desktop/blob/v1.2.1-beta.1/scripts/windows/components.py).

The [CycloneDX 1.6 inventory](../releases/v1.2.1-beta.1.cdx.json) covers these 32 downloads, seven bundled inputs and one optional text model. The [generator](../scripts/review/beta_inventory.py) reads pinned files from Git. Hashes identify the specified archives or files. Delivery phase is marked for each entry. License expressions describe primary projects only. The inventory is intentionally marked incomplete for libraries nested inside upstream archives and other transitive dependencies. Consult the vendor notices before redistributing installed files.

## User feedback

[Report a test result](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?template=test-windows.yml) · [Public reports](https://github.com/JakubKownacki/Wallfice-Desktop/issues?q=is%3Aissue) · [GitHub release metadata](https://api.github.com/repos/JakubKownacki/Wallfice-Desktop/releases/tags/v1.2.1-beta.1)

Release counters can include repeat downloads and verification requests. Automated test runs and download counts cannot establish how many independent people use Wallfice.
