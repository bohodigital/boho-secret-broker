# Security

## Supported versions

This project is pre-release software. Until a stable release is published, only
the latest tagged version is expected to receive security fixes.

## Reporting a vulnerability

Do not include credentials, private keys, tokens, production hostnames, or other
sensitive data in a public issue. Contact the project maintainers privately using
the security contact published with the repository. Include a minimal
reproduction using dummy values and describe the affected version and platform.

## Important limitations

- Values necessarily exist briefly in client and receiver process memory. The
  project does not claim memory isolation from an administrator, debugger,
  compromised operating system, or malicious process running as the same user.
- The tool protects data in transit through OpenSSH. It does not replace endpoint
  hardening, disk encryption, backups, access reviews, or credential rotation.
- A stolen dedicated broker key can submit requests allowed by receiver policy.
  Remove the associated `authorized_keys` entry immediately and rotate affected
  credentials when compromise is suspected.
- Dedicated transfer keys do not expire or revoke themselves in version 0.2.0.
  Client handover requires an administrator to remove the key and verify the
  revocation manually.
- Version 0.2.0 does not provide quarantine or approval-based promotion. Client
  intake should use an isolated account or host with no production access.
- SSH prevents network replay within a connection, but the application does not
  provide global single-use request IDs. Overwrite controls make record and file
  rotation explicit; operators remain responsible for client authorization.
- KeePassXC encrypted record storage depends on the security of `keepassxc-cli`,
  its key file, receiver filesystem, and receiver account.
- Optional managed-file backups contain the previous secret in plaintext with
  private permissions. Disable backups when retaining the previous value is not
  acceptable.
- Receiver audit aliases and field IDs are metadata. Choose neutral aliases when
  their names would reveal sensitive business information.

## Deployment checklist

- Use a dedicated unprivileged receiver account.
- Require public-key SSH authentication and current cryptographic defaults.
- Verify host keys out of band before enrollment.
- Keep the dedicated client private key readable only by its user.
- Keep receiver data and destination directories mode `0700`.
- Keep target policy owned by root or the receiver user and not group/world
  writable.
- Review every destination and overwrite/backup choice.
- Monitor metadata-only audit outcomes without collecting process environments,
  command traces, or SSH payloads.
- Test rollback with dummy credentials before production use.
- Back up the encrypted vault and key file together using an encrypted backup.

## Security boundaries intentionally excluded

The project does not provide arbitrary shell commands, arbitrary destination
paths, unrestricted SCP/SFTP, generic secret retrieval, service restarts, `sudo`,
ownership changes, recursive directory synchronization, a hosted relay, or a web
dashboard.
