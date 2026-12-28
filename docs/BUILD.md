# Building Wallfice 1.0 for Windows x64

The [published source](https://github.com/JakubKownacki/Wallfice-Desktop/tree/2afd7e56a1efd0f4da42963b70286d3943da51ef) and the website have separate histories. For the Windows packages check out the exact source commit in a clean clone.

```sh
git checkout --detach 2afd7e56a1efd0f4da42963b70286d3943da51ef
```

Follow the [Windows build workflow](https://github.com/JakubKownacki/Wallfice-Desktop/blob/2afd7e56a1efd0f4da42963b70286d3943da51ef/.github/workflows/validate-3001.yml) for Python versions, locked components, packaging commands and installation checks. Run installer tests in a disposable Windows profile. The [build log](https://github.com/JakubKownacki/Wallfice-Desktop/actions/runs/52154506986) records which jobs ran.

Windows file metadata uses 3.0.0.11. The public packages use Wallfice 1.0. The installer is unsigned. Compare a downloaded package against the [published hashes](RELEASE.md). A local rebuild can have a different hash.

[Dependency information](Zaleznosci.md) · [Signing policy](WYDANIE.md) · [Contributing](../CONTRIBUTING.md)
