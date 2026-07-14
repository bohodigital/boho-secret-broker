# How it works

## The short version

Boho Secret Broker sends one bounded JSON request through OpenSSH standard input
to a forced receiver command. The SSH key cannot choose another command. The
receiver validates the request and either stores an encrypted record or writes a
small file to an administrator-defined alias.

The broker does not create a network service of its own. OpenSSH remains the
network transport, authentication layer, host-key verifier, and session
encryption provider.

## Request lifecycle

### 1. A value-free manifest defines the prompt

A record manifest describes the fields a user must supply:

```json
{
  "protocol_version": 1,
  "request_id": "example-onboarding",
  "reference": "example.service.primary",
  "fields": [
    {"id": "account", "kind": "text", "label": "Account"},
    {"id": "token", "kind": "secret", "label": "API token"}
  ]
}
```

The manifest is safe to review and version because it contains no values. The
client rejects a manifest containing a `value` property.

### 2. The client collects values

Text and choice values are read interactively. Secret values use a masked
prompt. A `file_secret` field reads a selected UTF-8 file directly and can
require valid JSON.

Values are placed into the in-memory protocol request. They are not appended to
the manifest or command arguments.

### 3. The client invokes OpenSSH

The client executes `ssh` with an argument vector and no local shell. It enables:

- batch mode;
- identity pinning;
- strict host-key checking;
- a selected `known_hosts` file;
- a bounded connection timeout; and
- no pseudo-terminal.

The serialized request is written to SSH standard input.

### 4. OpenSSH selects the forced receiver

The dedicated public key is installed with `restrict` and a forced command.
OpenSSH starts that receiver regardless of the command text supplied by the
client.

The key is therefore not a normal administration identity. It cannot be used by
the broker client to choose a shell or arbitrary server command.

### 5. The receiver validates before writing

The receiver reads one request, bounded to one MiB, and checks:

- protocol version;
- action;
- request, reference, target, and field identifiers;
- field count and encoded size;
- overwrite types;
- base64 validity;
- file size; and
- SHA-256 checksum.

Validation errors use stable codes and do not echo the rejected payload.

### 6A. Record storage

For `store`, fields are serialized into one versioned record and stored as a
KeePassXC entry. Vault writes are locked. The current encrypted database is
copied to one private rollback file before a change. A backend failure restores
that copy.

The SSH protocol has no action that returns an entry's secret value.

### 6B. Managed-file storage

For `put_file`, the receiver loads a private target policy. The client-supplied
target is only an alias. Host policy supplies:

- absolute destination path;
- file mode;
- smaller size limit if required;
- binary, UTF-8, or JSON validation;
- overwrite permission; and
- backup preference.

The receiver checks directory ownership, links, existing file type, ownership,
link count, and size. It writes through an exclusive temporary file, flushes the
file, atomically replaces the destination, and flushes the parent directory.

### 7. The receiver returns a receipt-like response

Successful responses contain identifiers, field IDs, counts, sizes, and outcome
metadata. They do not contain stored values.

## Logs

Client and receiver logs are metadata-only. They may contain:

- event and outcome;
- request ID;
- reference or target alias;
- field IDs;
- size or field count;
- exit code; and
- whether SSH output was present.

They are designed not to contain values, file paths, file hashes, raw SSH
output, or provider responses.

## Trust boundaries

The client trusts its local operating system, the selected configuration file,
private key, and pinned host key. The receiver trusts its local administrator,
target policy, KeePassXC installation, filesystem, and account isolation.

OpenSSH protects the network connection. It does not protect a value after an
endpoint is compromised.
