# Version 0.2.0 security review

Audit date: 2026-07-14

Version: 0.2.0

Scope: committed source, tests, examples, documentation, package metadata, built
wheel, and installed console entry points

## Outcome

No known high- or medium-severity findings remain from this review. The package
is still alpha software and has not received an independent third-party audit.
Production operators must review the residual risks below and test with dummy
credentials in an isolated receiver account.

## Review methods

- Manual review of trust boundaries, request parsing, subprocess use, filesystem
  operations, enrollment, logging, error handling, and documentation.
- Regression review confirming that the shared protocol and pure policy modules
  preserve protocol-v1 limits, validation, error codes, and receiver behavior.
- Windows unit and CLI tests.
- POSIX unit, permission, symlink, hard-link, atomic-write, backup, and
  forced-command-line construction tests.
- Ruff static checks.
- Strict mypy type checking.
- Bandit security analysis across all package source.
- Wheel build, isolated virtual-environment install, and all four installed
  console entry points.
- Source-tree and wheel-content scans for unexpected file types, generated build
  artifacts, internal identifiers, absolute workstation paths, IP addresses,
  private-key headers, and common provider-token formats.
- Source-distribution content inspection, including all public guides, examples,
  and tests declared by `MANIFEST.in`.

## Controls verified

### Transport

- OpenSSH is invoked with an argument vector and no local shell.
- Batch mode, identity pinning, strict host-key checking, connection timeout, and
  a caller-selected `known_hosts` file are enforced.
- SSH standard output and standard error are reduced to presence/exit metadata;
  their content is never written to client logs or error messages.
- Requests and responses have hard size limits.

### Client

- Manifests containing secret values are rejected.
- Secret prompts do not accept values through command arguments.
- Config and identity ownership/permissions fail closed on POSIX clients.
- Known-hosts files may be readable but may not be writable by group or others.
- Remote command configuration rejects shell metacharacters.
- Metadata log failures return sanitized errors instead of tracebacks or paths.

### Receiver

- The receiver supports a single request object per forced-command process.
- Protocol, action, identifier, field, base64, checksum, and size validation fail
  before writes.
- Errors use stable codes and never echo invalid payload content.
- The vault, key file, backups, locks, runtime directory, and audit log reject
  symbolic links, wrong owners, unsafe file types, and multiple hard links.
- Receiver state is created with a private process umask and private modes.
- Vault writes are serialized and keep one encrypted rollback copy.
- Managed files accept target aliases only; destination paths remain host policy.
- Target policy ownership and write permissions are validated.
- Destination directories must be receiver-owned and not group/world writable.
- Existing destinations and backups must be regular, singly linked,
  receiver-owned files within the target size limit.
- Writes use exclusive temporary files, `fsync`, atomic replacement, and a final
  directory `fsync`.
- Rotation requires receiver-policy permission plus explicit client permission.

### Enrollment

- Only Ed25519 public keys with the expected broker comment are accepted.
- `authorized_keys` installation uses an atomic private write.
- The installed key uses OpenSSH `restrict` and one forced receiver command.
- Existing different broker keys are not silently replaced.
- The generated private key is restricted with POSIX mode `0600` or a Windows
  user-only ACL.

### Release contents

- The repository contains source, tests, license, examples, Git text/ignore
  configuration, release metadata, and public documentation only.
- The wheel contains the Python package, console-entry metadata, license, and
  public package metadata only.
- Generated build directories and caches are rejected by the release verifier.

## Findings corrected during review

- Replaced a publish-in-place approach with a standalone repository and new Git
  history so private operational files and history cannot enter the release.
- Added host-side target aliases instead of generic SCP or client paths.
- Restricted managed-file modes to `0400` and `0600`.
- Added policy, state-file, destination, symlink, hard-link, ownership, and
  permission validation.
- Made managed-file writes atomic and durable across process completion.
- Added dual-consent overwrite and bounded private backups.
- Added stable sanitized errors and bounded broker responses.
- Prevented logging failures from exposing tracebacks or local paths.
- Corrected the documented policy mode so an unprivileged receiver can read a
  root-owned policy through a dedicated group without making it writable.
- Removed generated build and quality-tool files from the release tree.
- Corrected modern Python package-license metadata and verified the final wheel.

## Residual risks

- Secret values necessarily exist temporarily in process memory.
- A compromised endpoint or receiver account defeats application-level controls.
- A stolen broker identity can submit any request allowed by host policy.
- The application does not maintain a global single-use request-ID ledger.
- Optional managed-file backups retain the previous plaintext secret.
- The encrypted vault and key file reside on the same receiver by default;
  filesystem compromise can expose both.
- External dependencies include OpenSSH and, for record storage, KeePassXC CLI.
- Expiring grants, single-use enforcement, quarantine, and approval-based
  promotion are not implemented in version 0.2.0; isolated client intake still
  requires manual key revocation.
- No independent penetration test, fuzz campaign, or long-duration concurrency
  test has been completed.

## Required gate before production

Run a complete two-host test with a disposable receiver account, dummy secret
record, dummy managed-file creation and rotation, deliberate failure cases,
authorized-key removal, and vault/file rollback. Review the exact target policy
and backup behavior before admitting real credentials.
