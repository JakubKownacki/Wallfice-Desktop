# Privacy and system changes

Build 3.0.0.11 does not include publisher Google sign-in. Local EML import works independently. Saving an app password requires opting in. Disconnecting an account does not remove earlier project copies or backups. Reply export creates a local draft.

Optional local voices require explicit consent for downloads from PyPI, Hugging Face and their delivery networks, including a one-time exception when offline. Providers receive the IP address and requested package names. No caption text or recordings are sent. Close the app and remove the models/piper subdirectory under the data directory to remove these files.

Commands and selected attachments are processed locally. Files are saved under Documents / Wallfice, which may be synced by your operating system.

[Polski](PRIVACY.md) · [Release record](RELEASE.md) · [Report a concern](../SECURITY.md)

This summary describes Wallfice 3.0.0 RC7 for Windows x64. The installer links to the [Polish notice shipped in this release](../PRIVACY.md) before installation.

Studio project files (.wcv and .wslides) contain form data, the source text and any portrait added to the CV. Review exported PDF or PPTX files before sharing. The photo gallery can show embedded GPS coordinates locally.

## Installation

The desktop app installs for the current Windows user. Online setup selects the optional 2.50 GB Qwen3 download from Hugging Face by default. Uncheck it before installation to skip it. The online installer also downloads 32 required packages (561,971,839 bytes in total) over HTTPS. The components.json manifest records the source URLs and file hashes. These requests disclose the client's IP address, requested file and installer user agent to the providers and their delivery networks. They do not upload documents or the local profile. Close the setup wizard before choosing Install if you do not want those downloads.

| Provider | Purpose |
| --- | --- |
| [Python Package Index](https://policies.python.org/pypi.org/Privacy-Notice/) | Windows packages from files.pythonhosted.org |
| [GitHub](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement) | Installer, release files and llama.cpp runtime |
| [Hugging Face](https://huggingface.co/privacy) | Speech model and an optional text model |
| [Argos Translate](https://argosopentech.com/) | Polish and English translation packages from argos-net.com |

The installer writes to the user’s Programs directory, adds Start menu shortcuts and registers the uninstaller under the current user. Explorer integration and the text model download are optional. A desktop shortcut can be created on the first page. [Installer source](../scripts/windows/Wallfice.nsi)

## What stays on the computer

Document editors, OCR, transcription, subtitle translation and local model inference process content on the computer. The local profile may contain document copies, mail and attachments, analysis, file paths, indexes and settings. The default profile is `%LOCALAPPDATA%\Wallfice`. A custom WALLFICE_HOME or a relocated workspace may change the location. Exported files, backups and synchronized folders can exist elsewhere. Anyone with access to an unlocked account may be able to read local data.

## Optional features

- **Mail.** Connecting a mailbox uses the configured provider, including [Google](https://policies.google.com/privacy) for Gmail via its read-only OAuth scope or IMAP over TLS. Mail and attachments can be stored locally. Disable automatic import and revoke unwanted [account connections](https://myaccount.google.com/connections) or app passwords to stop access. Imported data remains. The optional [Gmail extension](../rozszerzenie-gmail/manifest.json) runs on Gmail pages and connects to the app on the same computer.
- **AI.** The text assistant can download an additional model of about 2.5 GB with consent. A local file may be used instead. The [local inference server](../src/wallfice/ai/engine.py) uses 127.0.0.1. You can skip the text model and still use document editors and subtitles.
- **Browser.** Choosing Google search sends the query to Google. Following links and previewing web pages can contact other sites. Their privacy policies apply.
- **Local sharing.** Phone scanning, delivery forms and transfers can open temporary services on the local network. Scanning, delivery forms and transfers use HTTPS with a temporary self-signed certificate. Verify its SHA-256 fingerprint on both devices. Stop if verification is unavailable or the values differ. Use a trusted network, share session links only with the intended device and close the session after use.
- **Reminders.** Enabling [scheduled reminders](../src/wallfice/ui/alarm_task.py) requires a confirmation. This creates a Windows task that can check deadlines every five minutes after sign-in, even after the main window closes. Use the same control to remove it.

## Uninstalling and deleting data

Close Wallfice. In Windows Settings, find Wallfice 3.0.0 under Apps and choose Uninstall. The uninstaller removes known application files and integration entries for this installation. It preserves the user profile. Before removing personal data, identify all active profile locations, exports, backups and cloud copies. Other Wallfice versions may share the same profile. Keep needed backups first and manage external account permissions separately.

GitHub issues are public. Use synthetic data for reports. Do not share mail, profiles, credentials, personal information or screenshots containing them.

### Offline installation

The [USB wizard](USB.md) uses GitHub Releases to download the RC7 installer, four speech parts and five Qwen parts. GitHub and its delivery networks receive the IP address and file requests. The wizard checks the files in the selected folder and can reuse verified parts. Transfer the whole folder to the destination computer. Wallfice-Instaluj.exe checks files locally.

The separate ZIP can still save settings and file history in the local profile. Removing its extracted folder does not clear that profile. The Python network guard does not sandbox native code or child processes.

## Encrypted copies and recordings

The vault creates a separate encrypted file. The original remains readable. Exported plaintext in monitored folders can be indexed. The password fields clear after use, on closing or after 90 seconds of inactivity. This cannot guarantee erasure of memory, backups or operating system history. Forgotten passwords cannot be reset. A transcript and its editable JSON file contain readable text, the source filename and a digest. A business archive can include prices and private financial data even when the website omits them.
