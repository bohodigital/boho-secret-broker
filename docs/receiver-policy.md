# Receiver policy

## Environment variables

The receiver supports these optional environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `BOHO_SECRET_BROKER_DATA_ROOT` | `/var/lib/boho-secret-broker` | Vault and key-file directory |
| `BOHO_SECRET_BROKER_RUNTIME_ROOT` | `<data-root>/runtime` | Locks and audit state |
| `BOHO_SECRET_BROKER_VAULT` | `<data-root>/secrets.kdbx` | KeePassXC database |
| `BOHO_SECRET_BROKER_KEY_FILE` | `<data-root>/secrets.keyfile` | KeePassXC key file |
| `BOHO_SECRET_BROKER_FILE_TARGETS` | `/etc/boho-secret-broker/file-targets.json` | Managed-file target policy |
| `BOHO_SECRET_BROKER_AUDIT` | `<runtime-root>/audit.jsonl` | Metadata-only receiver audit |
| `BOHO_SECRET_BROKER_KEEPASSXC_CLI` | `/usr/bin/keepassxc-cli` | KeePassXC CLI executable |

Set receiver environment in a locked-down service or account configuration. Do
not put secret values in environment variables.

## File-target schema

```json
{
  "version": 1,
  "targets": {
    "example.service.signing-key": {
      "path": "/opt/example/secrets/signing-key.pem",
      "mode": "0600",
      "max_bytes": 131072,
      "content_format": "utf8",
      "allow_overwrite": true,
      "backup": true
    }
  }
}
```

Target IDs are stable lowercase aliases. Paths must be absolute and may not use
`..` or symbolic links. Allowed modes are `0400` and `0600`. Content formats are:

- `binary`: no content parsing.
- `utf8`: reject invalid UTF-8.
- `json`: reject invalid UTF-8 or JSON.

`allow_overwrite` is only one half of rotation approval. The client must also use
`--allow-overwrite`. When `backup` is true, the previous file is retained as a
private dotfile named `.<filename>.previous` in the same directory.

The destination directory must exist, be owned by the receiver account, avoid
symbolic links, and not be writable by group or others. Existing destinations
and backups must be regular, singly linked files owned by the receiver account
and no larger than the target limit.

## Disabling managed files

Leave the target policy absent or remove all targets. The `probe` response will
report that managed files are unavailable. Encrypted record storage continues to
work independently.
