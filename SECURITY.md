# Security policy · Bezpieczeństwo

Build 3.0.0.11 is unsigned and for testing only. The version alert for Pillow remains open even though the packaged runtime excludes both ImageMath modules. Use synthetic reproductions without credentials or personal documents. Keep existing signature and release checks enabled.

**Polski** · Zgłoszenie na GitHubie może być publiczne. Nie dołączaj danych logowania, zrzutów z korespondencją, prywatnych dokumentów ani plików profilu. Jeśli na karcie [Security](https://github.com/JakubKownacki/Wallfice-Desktop/security) widzisz **Report a vulnerability**, użyj prywatnego formularza. Gdy tej opcji brak, [poproś o prywatny kanał kontaktu](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?title=Private%20security%20contact%20requested) bez ujawniania szczegółów. Powstrzymaj się od korzystania z podejrzanego pliku.

## Reporting privately

Use **Report a vulnerability** on the [Security tab](https://github.com/JakubKownacki/Wallfice-Desktop/security) when available. Otherwise [request a private channel](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new?title=Private%20security%20contact%20requested) with just the title. Wait for a private channel before sharing technical details. The maintainer is [@JakubKownacki](https://github.com/JakubKownacki).

Privately include the affected version, Windows version, expected and observed behavior, impact and a minimal example using invented data. For suspected distribution problems include the source URL and SHA-256. Never send live credentials, mailboxes, documents, keys, or identifiable student data. Ordinary product feedback belongs in [Issues](https://github.com/JakubKownacki/Wallfice-Desktop/issues/new/choose).

## Supported scope

Reports are welcome for the current source on main and the [public 3.0.0 RC7 prerelease](https://github.com/JakubKownacki/Wallfice-Desktop/releases/tag/v3.0.0-rc.7). The prerelease is unsigned. Older private prototypes are outside the public release process. There is no guaranteed response time.

## Verifying a download

The [release record](docs/RELEASE.md) identifies the source commit, installer, SHA-256, license notices and Windows tests. Keep Windows protection enabled. If a hash differs, discard that download and report the discrepancy. If Windows blocks the installer, stop and consult the device administrator. A hash match alone does not authenticate a publisher.

The maintainer checks the report on an isolated profile, reviews the affected build and dependencies, and coordinates a fix or withdrawal when warranted. A corrected binary needs a new release, checksums and test evidence. For an incident involving signed software, the maintainer must also coordinate with the signing provider.

See [Code signing policy](docs/WYDANIE.md) and [privacy and data flows](docs/PRIVACY.en.md).


## Candidate verification

Run the [local security checks](docs/audit/PROCEDURA.md) before considering a candidate. The migration archive belongs in an isolated test directory. Never attach profiles, mail, raw crash dumps, access tokens or account information to a public issue. The [candidate report](docs/RELEASE.md) distinguishes exercised controls from unverified areas. The local installer has no confirmed publisher signature.
