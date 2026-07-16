# Contributing

Thanks for helping improve Boho Secret Broker. Security, interoperability,
documentation, tests, and small focused fixes are especially welcome.

## Before opening a change

- Search existing issues and pull requests.
- Use dummy credentials, example hostnames, and neutral file aliases.
- Never include real keys, tokens, receiver paths, private hostnames, logs, or
  screenshots containing personal or operational information.
- Open a private security report instead of a public issue for vulnerabilities;
  see [SECURITY.md](SECURITY.md).

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

## Required checks

```bash
python -m unittest discover -s tests -v
ruff check src tests scripts
mypy --strict src scripts/verify_release.py
bandit -q -r src scripts
python scripts/verify_release.py
```

Linux is required to exercise POSIX receiver permissions and atomic-write
behavior. Windows runs the cross-platform client tests and skips those bounded
POSIX cases.

## Pull requests

Keep changes focused and explain the security impact. Add regression tests for
behavior changes. Update public documentation when commands, configuration, or
trust boundaries change. Pull requests must pass CI and the release-tree scan.

By contributing, you agree that your contribution is licensed under the MIT
License in [LICENSE](LICENSE).
