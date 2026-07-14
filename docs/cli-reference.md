# CLI reference

Boho Secret Broker installs four console commands. All commands return exit code
zero on success and nonzero on validation, transport, policy, or backend failure.
Secret values must never be supplied as command-line arguments.

## `boho-secret-broker`

Global options:

- `--version`: print the installed version.
- `--config PATH`: select a client configuration file.
- `--host-profile NAME`: select a configured receiver; default is `default`.
- `--json`: return machine-readable JSON, including sanitized `error_code` values.

### `probe`

```bash
boho-secret-broker --host-profile production probe
```

Requests protocol capabilities. It does not initialize or read the encrypted
vault. The response reports supported actions, request/file limits, and whether
a managed-file policy is available.

### `validate MANIFEST`

```bash
boho-secret-broker --json validate ./request.json
```

Validates a value-free intake manifest locally. It does not require a receiver
connection. A manifest containing a `value` property is rejected.

### `store MANIFEST`

```bash
boho-secret-broker --host-profile production store ./request.json
```

Prompts interactively for every manifest field and sends the record through the
forced-command SSH connection. `secret` fields use a hidden prompt. `file_secret`
fields read a UTF-8 file without copying it to a staging location.

Use `--allow-overwrite` only for an intentional rotation:

```bash
boho-secret-broker --host-profile production \
  store ./request.json --allow-overwrite
```

### `put-file TARGET FILE`

```bash
boho-secret-broker --host-profile production \
  put-file example.service.signing-key ./signing-key.pem
```

Reads up to 512 KiB, sends base64 content plus a SHA-256 integrity value, and
requests the named host-policy target. The client cannot submit a destination
path. Rotation requires `--allow-overwrite` and an overwrite-enabled receiver
target.

## `boho-secret-broker-receiver`

The receiver normally runs without arguments as an OpenSSH forced command and
reads one JSON request from standard input.

Administrative options:

- `--version`: print the receiver version.
- `--check-policy`: validate the configured target policy and print only the
  target count or a sanitized error.

Do not expose this process through a TCP listener or unrestricted shell wrapper.

## `boho-secret-broker-enroll`

```bash
boho-secret-broker-enroll \
  --host broker.example.net \
  --user secretbroker \
  --bootstrap-identity ~/.ssh/id_ed25519 \
  --host-profile production
```

Required options:

- `--host`: receiver DNS name or address.
- `--user`: dedicated receiver account.
- `--bootstrap-identity`: existing identity used only to install the new key.

Optional options select `known_hosts`, config path, profile, timeout, and custom
installed command paths. Remote command values accept path-like tokens only;
shell metacharacters are rejected.

## `boho-secret-broker-install-key`

This receiver-side administrator command accepts one Ed25519 public key on
standard input and installs a `restrict,command="..."` entry. It refuses unsafe
SSH directories, unsafe `authorized_keys` files, malformed keys, and silent
replacement of a different broker key.

## Client state locations

- Windows: `%LOCALAPPDATA%\BohoSecretBroker`
- macOS: `~/Library/Application Support/BohoSecretBroker`
- Linux and other POSIX clients: `$XDG_STATE_HOME/boho-secret-broker`, or
  `~/.local/state/boho-secret-broker` when `XDG_STATE_HOME` is unset

`BOHO_SECRET_BROKER_STATE` overrides the client state root. The configuration,
dedicated identity, and metadata-only logs live below that directory.
