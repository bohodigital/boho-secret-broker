# Installation

This guide uses a dedicated receiver account named `secretbroker`. Adjust the
name to match your environment.

## Client installation

Requirements:

- Python 3.11 or newer.
- OpenSSH client tools on `PATH`.

Install from a checked-out tag:

```bash
python -m pip install .
```

Or use an isolated application environment:

```bash
pipx install .
```

Confirm:

```bash
boho-secret-broker --version
boho-secret-broker-enroll --help
ssh -V
ssh-keygen -V
```

## Receiver account

Create an unprivileged account using your operating system's account-management
tools. It must not have sudo access and should be used only for the broker.

Install the same tagged package version into a virtual environment or other
controlled Python installation. Confirm:

```bash
boho-secret-broker-receiver --version
boho-secret-broker-install-key --help
```

Install KeePassXC CLI if encrypted records will be used:

```bash
keepassxc-cli --version
```

## Receiver directories

```bash
sudo install -d -m 0700 -o secretbroker -g secretbroker \
  /var/lib/boho-secret-broker
sudo install -d -m 0755 /etc/boho-secret-broker
```

The receiver creates its encrypted vault, key file, locks, and audit state under
the private data root. Environment overrides are listed in
[Receiver policy](receiver-policy.md).

## Host-key verification

Obtain the receiver's SSH host-key fingerprint through a channel independent of
the SSH connection. Add the verified host key to the client's selected
`known_hosts` file before enrollment.

The client enforces strict host-key checking. It does not provide an option to
silently accept an unknown host.

## Enrollment

Enrollment needs an existing bootstrap SSH identity that can run the installed
key helper as the receiver user. The bootstrap private key remains on the
client.

```bash
boho-secret-broker-enroll \
  --host broker.example.net \
  --user secretbroker \
  --bootstrap-identity ~/.ssh/id_ed25519 \
  --known-hosts ~/.ssh/known_hosts \
  --host-profile production
```

Enrollment creates a dedicated Ed25519 identity in the platform's user-state
directory and stores a private host profile. On POSIX, the files must be owned
by the current user and inaccessible to group and others. On Windows, the
private-key ACL is reduced to the current user.

## Verify the receiver

```bash
boho-secret-broker --json --host-profile production probe
```

`probe` confirms transport and reports receiver capabilities without reading a
secret. Encrypted-vault readiness is also checked internally before the first
record is stored; use a dummy record on an isolated receiver for an end-to-end
storage test.

## File targets

Copy and edit the public example on the receiver. Use only absolute paths owned
by the receiver account.

```bash
sudo install -m 0640 -o root -g secretbroker \
  examples/file-targets.example.json \
  /etc/boho-secret-broker/file-targets.json

sudo -u secretbroker boho-secret-broker-receiver --check-policy
```

## Upgrades

1. Back up the encrypted vault and key file together.
2. Install the new version into a separate virtual environment.
3. Run the release tests and receiver policy check.
4. Probe with dummy credentials or a disposable receiver.
5. Update the forced-command executable path if it changed.
6. Retain the previous environment until verification is complete.

## Removal

Remove the exact forced-command public-key line from the receiver account's
`authorized_keys` file. Remove the corresponding private identity and host
profile from the client only after confirming it is no longer needed.

Do not delete the encrypted vault, key file, or managed-file backups until their
retention requirements have been reviewed.
