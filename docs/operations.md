# Operations

## Health checks

Use `probe` for a read-free transport and capability check:

```bash
boho-secret-broker --json --host-profile production probe
```

On the receiver, validate managed-file policy without processing a request:

```bash
boho-secret-broker-receiver --check-policy
```

## Audit review

Review outcomes, request IDs, aliases, and field IDs. Treat those identifiers as
metadata and choose neutral names when they could reveal sensitive business
information.

Do not enable command tracing, process-environment capture, or raw SSH output
collection around the broker.

## Rotation

Record rotation requires explicit client approval. Managed-file rotation
requires both host policy and explicit client approval.

After rotation:

1. Validate the consuming service through a secret-safe health check.
2. Retain the rollback artifact only as long as required.
3. Revoke the old external credential at its provider.
4. Record the outcome without recording the value.

## Backup

Back up the encrypted database and key file together inside an encrypted backup
system. Possession of both may be sufficient to read the database.

Managed-file backups are plaintext private files. Disable target backups where
retaining the previous value is unacceptable.

## Incident response

If a broker identity is lost or stolen:

1. Remove its exact `authorized_keys` line.
2. Confirm the identity can no longer run `probe`.
3. Review metadata-only audit outcomes for unexpected request IDs or aliases.
4. Rotate any credential that may have been submitted or replaced.
5. Review host integrity before reenrollment.

If the receiver is compromised, assume values present in its vault, key file,
managed files, backups, and process memory may be exposed.

## Upgrade validation

Before replacing a receiver version:

- run unit and static checks;
- build and inspect wheel and source distribution;
- test in an isolated account;
- verify forced-command denial of shell and forwarding;
- exercise successful and rejected store/file flows;
- inspect logs; and
- retain the prior executable and configuration for rollback.
