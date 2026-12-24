# Współpraca · Contributing

For the desktop build, use synthetic inputs in a temporary WALLFICE_HOME. Every change to a document transformation needs a regression that reopens its output and checks the original. Record results in [the release register](docs/odbior/README.md). Never commit OAuth clients or real mail.

Issues and pull requests in Polish or English are welcome. **Najprostsza pomoc** to wykonanie jednego [scenariusza testowego](docs/TESTY.md) na własnych przykładowych danych i opisanie wyniku. Nie publikuj danych prywatnych. Problemy z bezpieczeństwem zgłaszaj zgodnie z [SECURITY.md](SECURITY.md).

[RC2 release checks](docs/RELEASE.md) · [Build guide](docs/BUILD.md) · [Screenshot gallery](docs/Galeria.md)

## Code changes

1. Start a branch from main. Keep each change focused, explain who benefits and include a regression test for a fix. Use the existing Polish interface vocabulary.
2. Work in a disposable profile. Use fictional examples from the repository. Never attach credentials, a mailbox, personal documents or telemetry. Keep generated binaries and downloaded packages out of Git.
3. For an added package or model, record the upstream project, exact version, license, download origin, SHA-256 and redistribution terms. Explain network requests, user choices, disk changes, removal and any data left behind. Update [privacy information](PRIVACY.md) and [dependency notices](docs/Zaleznosci.md) as appropriate.
4. Include only contributions you may share under [GPL-3.0-only](LICENSE). Keep third-party notices and terms intact. Document generated materials and modified assets.
5. Open a pull request with the relevant test results. [@JakubKownacki](https://github.com/JakubKownacki) reviews outside changes before merging, including build scripts and workflow changes. No contributor needs signing credentials. Requests to sign release files require a separate manual review.

## Quick checks

Use a clone with the history of the public beta, Python 3.12 and Git. From the repository root run these offline checks.

```bash
python -I scripts/review/check.py
python tools/prepare.py --graphics-only
python scripts/review/resources.py
python scripts/windows/test_usb_download.py
python -I scripts/review/beta_inventory.py
python scripts/windows/test_components.py -v
python scripts/review/test_installation.py -v
```

The inventory check reads the tagged source from Git. A shallow clone may lack that commit. The tests cover the signing templates and version metadata, repository hygiene, installer downloads and integrity checks. They use synthetic inputs. They do not request a certificate or install Wallfice.

To check the website and [catalogue](docs/Funkcje.md), use a development environment with the application dependencies installed. In Bash run `PYTHONPATH="$PWD/src:$PWD" python scripts/review/site_catalog.py --check`. The [Linux test script](scripts/review/quality.sh) lists the dependencies and sample data setup. The [RC2 packaging guide](docs/BUILD.md) covers the separate installer checks.

For Windows development, use Python 3.12 x64 and [Start_dev.cmd](scripts/Start_dev.cmd) in a separate working copy. It creates a virtual environment and downloads dependencies and caption models. Set `WALLFICE_HOME` to an empty test directory before launching. The development environment differs from the packaged runtime. See [the build guide](docs/BUILD.md) and [Windows workflow](.github/workflows/test-windows.yml) for packaging and integration tests. Some older scenarios in tests require private historical fixtures that are intentionally omitted.

## Community standards

Use concrete examples, give others room to disagree, and keep discussions respectful. Harassment, unsolicited advertising, fake reviews and publication of private data are unacceptable. Ask the maintainer for a private contact channel in case of abuse, without exposing anyone's personal information in public.
