# Boho Secret Broker

[![CI](https://github.com/bohodigital/boho-secret-broker/actions/workflows/ci.yml/badge.svg)](https://github.com/bohodigital/boho-secret-broker/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-2F6B55.svg)](LICENSE)
[![Transport: OpenSSH](https://img.shields.io/badge/Transport-OpenSSH-D76A45?logo=openssh&logoColor=white)](docs/architecture.md)
[![No hosted relay](https://img.shields.io/badge/Hosted_relay-none-123B39)](docs/how-it-works.md)

<p align="center">
  <img src="docs/images/boho-secret-broker-overview.png" alt="Boho Secret Broker desktop overview" width="920">
</p>

<p align="center">
  <a href="docs/installation.md">Install</a> ·
  <a href="docs/gui.md">Desktop GUI</a> ·
  <a href="docs/cli-reference.md">CLI</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="SECURITY.md">Security</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

Boho Secret Broker is a small, self-hosted tool for moving passwords, API
tokens, private keys, certificates, and small configuration files over SSH
without putting their values in chat, email, command arguments, request files,
or third-party secret services.

It combines four existing ideas instead of inventing a new transport:

1. OpenSSH authenticates the client and encrypts the connection.
2. A forced command prevents the transfer key from opening a shell.
3. The receiver accepts only a small versioned JSON protocol.
4. Host policy decides which vault reference or file target may be changed.

The client runs on Windows, macOS, and Linux. The receiver runs on a POSIX host
with OpenSSH. The project has no hosted relay, web dashboard, telemetry service,
or required vendor account.

> Version 0.2.0 is alpha software. Use dummy credentials in a disposable
> receiver account before considering production use.

## Desktop client

The optional Tk desktop client uses the same validated payload builders and SSH
transport as the CLI. It adds no hosted service, browser session, telemetry, or
second receiver protocol.

| Secret records | Managed files |
| --- | --- |
| ![Masked secret form driven by a value-free manifest](docs/images/boho-secret-broker-store.png) | ![Small file transfer using a host-controlled target alias](docs/images/boho-secret-broker-file.png) |
| Values are entered locally into a value-free manifest and secret fields are masked. | The client sends an approved alias; the receiver—not the client—selects the destination path. |

| Connection boundaries |
| --- |
| ![Connection screen showing the fixed SSH boundaries](docs/images/boho-secret-broker-connection.png) |
| The connection view makes host-key checking, the dedicated transfer identity, forced command, and metadata-only audit boundary visible. |

Run the public dummy-data interface without a receiver or network action:

```bash
boho-secret-broker-gui --demo
```

See the [desktop GUI guide](docs/gui.md), including the reproducible headless
screenshot workflow used for these images.

## What it is for

Boho Secret Broker currently supports two practical workflows.

### Recurring broker

A trusted operator keeps a dedicated broker profile and uses it whenever a
credential must be added or rotated. Secret records are stored in an encrypted
KeePassXC database. Small files are written only to administrator-defined target
aliases.

This is useful for:

- initial service provisioning;
- periodic API-key rotation;
- synchronizing a bounded key or configuration file;
- maintaining several receivers through named host profiles; and
- automation that needs stable JSON results without exposing secret values.

See [Recurring broker guide](docs/recurring-broker.md).

### Controlled client handover

The same forced-command design can be used to give a client a dedicated transfer
identity that can submit a specific record but cannot open a shell, forward
ports, browse directories, select a server path, or retrieve stored values.

Version 0.2.0 provides the secure transport, value-free manifests, restricted
key enrollment, and policy-gated receiver. Expiring single-use grants,
quarantine receipts, and promotion are planned but are not implemented yet.
Until they are, client handover identities must be created and removed manually
and should use a dedicated receiver account or isolated host.

See [Client handover guide](docs/client-handover.md) for the safe current pattern
and the exact limitations.

## How it works

```text
operator or client
    |
    |  value-free manifest + interactive secret input
    v
cross-platform Python CLI
    |
    |  JSON on SSH standard input
    v
OpenSSH forced command
    |
    v
POSIX receiver
    |-- encrypted record --> KeePassXC database
    `-- target alias -----> approved small file
```

The transfer identity is installed with OpenSSH `restrict` and one forced
receiver command. The client cannot replace that command with a shell, SCP,
SFTP, a port forward, or another program.

Record manifests contain labels and field definitions but no values. Values are
prompted at runtime and exist briefly in client memory, SSH buffers, receiver
memory, and the selected storage backend.

For files, the client sends a target alias and content. It never sends a remote
path. The receiver resolves that alias through a private host policy, verifies
the size and SHA-256 checksum, validates the configured content format, and uses
a locked atomic write.

Read the detailed [Architecture](docs/architecture.md) and
[How it works](docs/how-it-works.md) guides.

## Current capabilities

- Cross-platform Python client and CLI.
- POSIX forced-command receiver.
- Multiple named SSH host profiles.
- Strict host-key verification with a selected `known_hosts` file.
- Interactive masked secret collection.
- UTF-8 text, JSON-file, choice, and secret manifest fields.
- Encrypted KeePassXC record storage.
- Policy-gated files up to 512 KiB.
- Binary, UTF-8, and JSON target validation.
- Explicit dual-consent file rotation.
- Atomic writes, file locking, and bounded backups.
- Metadata-only client and receiver logs.
- Stable JSON output and sanitized error codes.
- No generic remote secret-read action.

## Not implemented yet

- Expiring or single-use SSH grants.
- Client invitation bundles.
- Quarantine and approval receipts.
- Automated promotion from quarantine.
- A general recurring secret-consumer runner.
- End-to-end payload sealing beyond SSH transport encryption.
- A web dashboard. A cross-platform desktop GUI is available in the current
  development tree and will ship in the next tagged release.

Those items are tracked in the public [Roadmap](docs/roadmap.md).

## Requirements

Client:

- Python 3.11 or newer.
- OpenSSH `ssh` and `ssh-keygen`.

Receiver:

- A POSIX host with OpenSSH.
- Python 3.11 or newer.
- `keepassxc-cli` for encrypted record storage.
- A dedicated unprivileged receiver account.

## Install

Install from a checked-out release:

```bash
python -m pip install .
```

For an isolated client installation:

```bash
pipx install .
```

PyPI publication is planned but is not part of the 0.2.0 GitHub release. Do not
assume `pip install boho-secret-broker` is available until the PyPI project is
linked from the repository.

The receiver should install the same tagged version as its clients. Confirm the
entry points:

```bash
boho-secret-broker --version
boho-secret-broker-receiver --version
boho-secret-broker-enroll --help
boho-secret-broker-install-key --help
```

The graphical client can be previewed safely without configuration or network
access:

```bash
boho-secret-broker-gui --demo
```

See the [GUI guide](docs/gui.md) for normal operation, supported screens,
security behavior, and offline demo mode.

See [Installation](docs/installation.md) for receiver account, permissions,
host-key, enrollment, upgrade, and removal instructions.

## Quick start

The following example assumes the package is installed on both machines, the
receiver account exists, and the receiver host key is already in the client's
`known_hosts` file.

### 1. Prepare the receiver

As an administrator, create private state and configuration directories:

```bash
sudo install -d -m 0700 -o secretbroker -g secretbroker \
  /var/lib/boho-secret-broker
sudo install -d -m 0755 /etc/boho-secret-broker
```

The receiver process must not run as root.

### 2. Enroll a dedicated key

Use an existing SSH identity once to install a new forced-command public key:

```bash
boho-secret-broker-enroll \
  --host broker.example.net \
  --user secretbroker \
  --bootstrap-identity ~/.ssh/id_ed25519 \
  --host-profile production
```

Enrollment generates a new Ed25519 key locally. It never copies the bootstrap
private key.

### 3. Probe the receiver

```bash
boho-secret-broker --host-profile production probe
```

The probe reports protocol and storage capabilities without reading a secret.

### 4. Validate a value-free manifest

Copy [request.example.json](examples/request.example.json), then edit its labels,
field definitions, request ID, and stable reference. Never add a `value` field.

```bash
boho-secret-broker validate ./request.json
```

### 5. Store the record

```bash
boho-secret-broker --host-profile production store ./request.json
```

The CLI prompts for values and sends them directly through SSH. To rotate an
existing reference, approval must be explicit:

```bash
boho-secret-broker --host-profile production \
  store ./request.json --allow-overwrite
```

## Deliver a small file

The receiver administrator first installs a target policy based on
[file-targets.example.json](examples/file-targets.example.json). Only that policy
contains destination paths.

```bash
sudo install -m 0640 -o root -g secretbroker \
  examples/file-targets.example.json \
  /etc/boho-secret-broker/file-targets.json
```

The destination directory must already exist, be owned by the receiver account,
and not be group- or world-writable.

```bash
boho-secret-broker --host-profile production \
  put-file example.service.signing-key ./signing-key.pem
```

An existing file is replaced only when both host policy and the client command
allow it:

```bash
boho-secret-broker --host-profile production \
  put-file example.service.signing-key ./signing-key.pem --allow-overwrite
```

## Commands

| Command | Purpose |
| --- | --- |
| `probe` | Report receiver capabilities without reading a secret |
| `validate MANIFEST` | Validate a value-free request definition locally |
| `store MANIFEST` | Prompt for fields and store an encrypted record |
| `put-file TARGET FILE` | Deliver a small file to a host-controlled alias |
| `boho-secret-broker-enroll` | Create and enroll a dedicated transfer identity |
| `boho-secret-broker-install-key` | Install the restricted public key on a receiver |

Every command and exit behavior is covered in the
[CLI reference](docs/cli-reference.md).

## Security boundaries

The project is designed to prevent a transfer identity from becoming a general
SSH account. It also tries to keep secret values out of ordinary logs and
configuration files.

It cannot protect a secret from:

- a compromised client machine;
- a compromised receiver account or operating system;
- an administrator or debugger inspecting process memory;
- theft of the dedicated transfer private key; or
- unsafe policy written by the receiver administrator.

Review [Security](SECURITY.md), the [Security audit](docs/security-audit.md), and
the [Operations guide](docs/operations.md) before production use.

## Documentation

- [Documentation index](docs/index.md)
- [How it works](docs/how-it-works.md)
- [Architecture](docs/architecture.md)
- [Installation](docs/installation.md)
- [Recurring broker guide](docs/recurring-broker.md)
- [Client handover guide](docs/client-handover.md)
- [Operations](docs/operations.md)
- [Receiver policy](docs/receiver-policy.md)
- [CLI reference](docs/cli-reference.md)
- [Desktop GUI](docs/gui.md)
- [Security](SECURITY.md)
- [Security audit](docs/security-audit.md)
- [Roadmap](docs/roadmap.md)
- [Changelog](CHANGELOG.md)

## Rollback and removal

Remove the dedicated forced-command line ending in `boho-secret-broker` from the
receiver account's `~/.ssh/authorized_keys` to revoke the client immediately.

Removing a file target from the host policy disables future delivery without
deleting the destination. Preserve encrypted vault and backup files until their
owner confirms they are no longer required.

## License

MIT. See [LICENSE](LICENSE).
