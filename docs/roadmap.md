# Roadmap

The roadmap is ordered by security and operational value. It is not a promise of
release dates.

## Completed in 0.2.0

- Plain-language product and workflow documentation.
- Recurring broker and controlled handover guides.
- Installation, operations, architecture, and roadmap documents.
- Shared protocol-v1 validation module.
- Shared managed-file policy normalization module.
- Protocol and policy regression tests.
- Source-distribution inclusion of public docs and examples.

## Next: recurring consumer profiles

- Fixed local reference per profile.
- Fixed executable and argument vector.
- Bounded field-to-environment mapping.
- Metadata-only doctor command.
- No generic secret-read action.
- Versioned service installation and rollback.

## Next: client intake

- Grant registry with atomic states.
- Expiration, revocation, and maximum-use enforcement.
- Quarantine backend.
- Opaque receipts.
- Manual approve, reject, and promote commands.
- Separate intake and promoter accounts.
- Automatic cleanup.

## Later: easier distribution

- PyPI publication.
- Signed release artifacts.
- Standalone Windows, macOS, and Linux clients.
- Signed invitation bundles.
- Short-lived OpenSSH certificates for larger installations.
- Optional client-side payload sealing with established tools.

## Explicit non-goals

- A hosted secret relay required for operation.
- Arbitrary remote commands or paths.
- A general remote secret-reading API.
- Replacing endpoint hardening or disk encryption.
- Inventing a new cryptographic transport.
