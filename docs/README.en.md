<img src="../src/wallfice/resources/wallfice-logo.png" width="148" alt="Wallfice">

# Wallfice 3.0.0 · release candidate for testing

Create documents, compare offers and keep your files and deadlines together in a Polish desktop workspace. You can edit local documents without registering, installing a language model or connecting a mailbox.

[Get the Windows x64 test installers](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/49836982469/artifacts/17018628703) · [Polski](../README.md) · [Tool catalog](rc3/KATALOG.md) · [Test report for c1eb460 (PL)](rc3/QA-c1eb460.md)

![Wallfice desktop with sample documents and calendar entries in Qt on Linux](site/desk.webp)

## Create a local project

Select **Utwórz projekt**. Enter a description, optionally request an outline with the local model and check each line. Select the files you need. The same reviewed PLN estimate can feed an editable spreadsheet, presentation, document and PDF. Prices are excluded from the generated website unless selected separately. Each export gets its own folder. The files are independent after export.

## First steps

Open a file with Ctrl+O. Save with Ctrl+S. Use Ctrl+K to find a tool or a document. Choose a result with the arrow keys, press Enter to open it and Esc to dismiss the list. Use Files to find drafts, and Settings to change the theme or disable the landscape.

## Installation and privacy

GitHub requires sign-in for this temporary download. Extract the archive, run **Wallfice-3.0.0-Windows-x64.exe** and click **Instaluj**. Online setup downloads about 3.06 GB with Qwen3 selected or 562 MB without it. It checks files and opens the app automatically. Offline includes local OCR, speech and translation components. Allow 2 GB for Offline or 5 GB for Full plus space for your work. Full uses the same Offline executable named **Wallfice-3.0.0-Full-Offline-x64.exe**, with all five verified Wallfice-Qwen.001 through .005 parts beside it. Keep their original names. Run only the executable. Model weights are separate from the GitHub archive. Gmail sync needs an internet connection.

The packages are unsigned. Keep system protections enabled. Use a disposable profile and separate backups of your files. Complex document elements may change during editing. Check AI and OCR output against the original. Installation was tested on Windows Server 2022. Clean Windows 10 and 11 x64 tests and fully disconnected installation are still pending.

[Build](BUILD.md) · [Test evidence in Polish](rc3/README.md) · [Privacy](PRIVACY.en.md) · [Security](../SECURITY.md) · [License](../LICENSE) · [Third-party notices](../THIRD-PARTY-NOTICES.md) · [Report a problem](https://github.com/JakubKownacki/Wallfice-Desktop/issues)
