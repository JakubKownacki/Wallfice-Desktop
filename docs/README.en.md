# Wallfice 1.2.1 RC1 for Windows

**15 December 2026 · Release candidate for testing on Windows x64**

[Polski](../README.md) · [Download source](https://github.com/JakubKownacki/Wallfice-Desktop/archive/refs/heads/release/final-candidate.zip) · [Release notes in Polish](../releases/notes-v1.2.1-rc.1.md) · [Build guide](BUILD.md) · [Privacy](PRIVACY.en.md) · [Code signing policy](../README.md#code-signing-policy)

Wallfice combines document editing, spreadsheets, presentations, PDF tools, local AI and media editing in a Polish-language desktop application. Try it without connecting a mailbox. On a separate Windows test account with Python 3.12 x64, extract the source archive and run [Start_dev.cmd](../Start_dev.cmd). The first launch downloads dependencies and captioning models. Use copies of your files.

RC1 fixes the missing Clock icon that prevented startup. It also improves small-screen navigation, spreadsheet safeguards, cost estimate printing, local AI task selection and cancellation. The Linux checks passed 519 tests and 120 file round trips. Of 119 launcher entries, 52 have evidence for the stated operation, 57 have partial coverage and 10 still need functional verification.

[Assessment](audit/README.md) · [Tool matrix](audit/macierz.csv) · [Test results](audit/testy.csv) · [Reproduction guide](audit/PROCEDURA.md) · [GitHub Actions](https://github.com/JakubKownacki/Wallfice-Desktop/actions?query=branch%3Arelease%2Ffinal-candidate)

![The Wallfice desktop with document, spreadsheet, presentation, PDF and video tools](audit/home-1920-125.png)

## Purpose and capabilities

Wallfice is an independent, Polish-language open-source desktop workspace for everyday office, creative and project work. Its goal is to bring document editing, file organization, multimedia and local AI into one application. The home screen supports tool discovery and text commands; individual editors retain their own commands.

The [release candidate](https://github.com/JakubKownacki/Wallfice-Desktop/tree/release/final-candidate) contains **119 registered launcher entries** across seven categories. These are source-code inventory counts, not a claim that every tool passed its tests or that the published beta contains this exact catalog. See the [complete Polish feature catalog](../README.md#pełny-katalog-narzędzi).

| Area | Entries | Examples |
| --- | ---: | --- |
| Documents and office | 14 | DOCX, XLSX, PPTX, document templates, CVs, mail merge, comparison and document studio. |
| PDF, photos and OCR | 15 | PDF bundling and comparison, OCR, scanning, image formats, image editing, ID photos and image-to-table. |
| Video, audio and music | 9 | Video editing, bilingual captions, audio extraction, Fala player, recording, meeting notes and albums. |
| AI, learning and creative tools | 12 | Optional local model, project questions and plans, local search, translation, learning, reader, books and web studio. |
| Mail and project work | 16 | Mail, optional Gmail, folder sources, cases, tasks, team, calendars, reminders, automation, projects and session recovery. |
| Finance, contracts and purchasing | 21 | Invoices, expenses, subscriptions, warranties, contracts, supplier offers, estimates, purchases and project reports. |
| Files, security and system | 32 | File recovery, search, backups, versions, ZIP, clipboard, duplicates, privacy, local profiles, accessibility and maintenance. |
| **Total** | **119** | **7 categories** |

Local text AI is optional. Mail synchronization, downloads and sharing may require a network connection; inspect and approve AI output and actions before use. OCR, legal review, translations and recovery have limitations. Wallfice is independent of Microsoft and Google and does not claim complete Microsoft Office compatibility.

## Release status

The candidate is unsigned. Clean Windows 10 and 11 installations, live Gmail, long model tasks and full redistribution clearance remain open. The earlier beta installer does not contain these fixes and shares the same installation folder. Keep Windows security protections enabled. The [historical beta record](RELEASE.md) documents the previous build only.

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
