# Wallfice for Windows

[Polski](../README.md) · [Release evidence](RELEASE.md) · [Build guide](BUILD.md) · [Privacy](PRIVACY.en.md) · [Code signing policy](../README.md#code-signing-policy)

Wallfice is an open-source Windows desktop application with a Polish interface. It combines everyday document editing with local media transcription and translation. Users can edit DOCX, XLSX and PPTX files, work with PDFs, organize correspondence and export captioned videos. The examples work without connecting a mailbox.

**[Windows x64 beta 1.2.1](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v1.2.1-beta.1)** · Unsigned test release · Windows 10 and 11 · 23 MB EXE · [SHA-256](../releases/v1.2.1-beta.1.sha256)

If Windows blocks the installer, keep protection enabled and consult the device administrator. You can inspect the code, screenshots, test logs and [dependency inventory](../releases/v1.2.1-beta.1.cdx.json) without installing anything.

![The Wallfice desktop with document, spreadsheet, presentation, PDF and video tools](screenshots/home.png)

## Try the included bilingual example

Choose **Studio filmu** on the home screen and then **Przykład PL + EN**. The app transcribes two sample recordings on the CPU, translates the captions and previews the result. Select **Napisy PL / EN** to edit the timing or translation before export. Review automatic translations for errors. Save a separate project for future edits and keep the original clips in place.

![Video editor showing a Polish recording with two caption tracks](screenshots/video.png)

![Caption editing table with timings and translations](screenshots/captions.png)

The [Windows integration test](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49294207893/job/151670591442) produced these screenshots from the actual application on an isolated demo profile. It also ran 27 regression tests, checked 2,679 installed component files, opened the main window and verified profile retention after uninstalling. This later build check is separate from the [original beta release record](RELEASE.md).

## Installation and data

The per-user installer needs about 1.5 GB of free space and downloads about 562 MB of pinned components. The setup wizard describes network access before installation. The local text model is optional and requires a separate download of about 2.5 GB. Editing and caption translation can run locally after installation. Explorer integration, scheduled reminders, mail connections and sharing have separate controls. For removal, select Wallfice 1.2.1 under Windows Settings → Apps → Uninstall. The local profile remains on disk.

## How to help

[Describe a test or a problem](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?template=test-windows.yml) in Polish or English. Include the version and steps, use fictional data and omit private paths or message contents. [Security reports](../SECURITY.md) should be handled privately.

Wallfice code is licensed under [GPL-3.0-only](../LICENSE). See [third-party notices](Zaleznosci.md) and [contribution guidance](../CONTRIBUTING.md).
