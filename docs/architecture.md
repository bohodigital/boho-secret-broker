# Architecture

## Components

### Client CLI

The client validates configuration and manifests, collects values, invokes
OpenSSH, validates the response, and writes metadata-only logs. Multiple named
host profiles can use different endpoints, identities, and pinned host-key
files.

### Enrollment CLI

Enrollment generates a dedicated Ed25519 key on the client, restricts the
private key, submits only the public key through an existing bootstrap SSH
identity, and records the new host profile.

### Authorized-key installer

The installer accepts one public-key format, creates private SSH state, writes
atomically, and installs `restrict` plus one fixed receiver command. A different
existing broker key is not replaced silently.

### Receiver

The receiver is a short-lived process started by sshd. It handles one request
and exits. It has no listening socket, daemon state, or worker pool.

### Protocol module

`protocol.py` owns protocol-v1 request limits, identifiers, decoding, and
normalization. Keeping validation separate makes it possible to add a future
grant-aware protocol without changing existing behavior.

### Policy module

`policy.py` normalizes managed-file target policy and validates content. The
receiver remains responsible for filesystem ownership, link, locking, and
atomic-write checks.

### KeePassXC backend

KeePassXC CLI provides the encrypted database format. The broker supplies a
private generated key file and calls the CLI without a local shell.

## Supported actions

| Action | Side effect |
| --- | --- |
| `capabilities` | None; reports protocol and file-policy availability |
| `status` | Verifies encrypted vault readiness |
| `store` | Creates or explicitly rotates one encrypted record |
| `put_file` | Creates or explicitly rotates one host-policy file target |

There is no remote read, list, delete, shell, restart, permission-change, or
arbitrary-path action.

## Versioning

Version 0.2.0 keeps protocol version 1 unchanged. Package versions and protocol
versions are intentionally separate. A future protocol version may add grants,
quarantine receipts, and promotion while receivers continue accepting protocol
1 during a documented compatibility window.

## Deployment shapes

### Recurring trusted broker

One dedicated receiver account stores encrypted records and approved managed
files. Trusted operators hold dedicated broker identities.

### Isolated client intake

Version 0.2.0 can be installed in a separate receiver account for a controlled
handover. That account must not have access to production paths or another
broker's vault. Expiration and removal are manual in this version.

The planned intake architecture adds an atomic grant registry, quarantine-only
storage, receipts, and a separately privileged promoter.
