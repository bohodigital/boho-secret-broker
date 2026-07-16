## What changed

Describe the focused change and why it is needed.

## Security impact

Explain changes to secret handling, SSH behavior, receiver policy, logging, or
state that crosses a trust boundary. Write `None` when not applicable.

## Validation

- [ ] Unit tests pass
- [ ] Ruff, mypy, and Bandit pass
- [ ] `scripts/verify_release.py` passes
- [ ] Documentation matches behavior
- [ ] No credentials, private paths, hostnames, or operational data are present
