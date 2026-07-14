# Recurring broker guide

Recurring mode is the primary capability in version 0.2.0. A trusted operator
keeps a dedicated broker identity and reuses it for provisioning and rotation.

## Recommended deployment

- Use one unprivileged account only for the receiver.
- Give each trusted operator a dedicated identity where practical.
- Pin the receiver host key.
- Keep manifests value-free and reviewable.
- Use stable neutral references and target aliases.
- Permit overwrites only where rotation is required.
- Review metadata-only audit outcomes.
- Back up encrypted vault and key files together.

## Record workflow

Create a manifest from `examples/request.example.json`:

```json
{
  "protocol_version": 1,
  "request_id": "example-service-rotation-2026-01",
  "reference": "example.service.primary",
  "allow_overwrite": false,
  "fields": [
    {"id": "account", "kind": "text", "label": "Account"},
    {"id": "token", "kind": "secret", "label": "Token"}
  ]
}
```

Validate without contacting the receiver:

```bash
boho-secret-broker validate ./request.json
```

Create the entry:

```bash
boho-secret-broker --host-profile production store ./request.json
```

Rotate only after reviewing the reference and receiver:

```bash
boho-secret-broker --host-profile production \
  store ./request.json --allow-overwrite
```

The receiver keeps one encrypted rollback copy before changing the database.

## File workflow

The administrator defines an alias in the private target policy. Clients receive
the alias, not the destination path.

```bash
boho-secret-broker --host-profile production \
  put-file example.service.config ./config.json
```

For rotation, host policy and the client must both permit replacement.

## Multiple receivers

Add separate objects under `hosts` in the private client configuration. Select
them with `--host-profile`:

```bash
boho-secret-broker --host-profile staging probe
boho-secret-broker --host-profile production probe
```

Each profile can use a different SSH identity and `known_hosts` file.

## Automation

Use `--json` when an operator or wrapper needs a stable result:

```bash
boho-secret-broker --json --host-profile production probe
```

Do not pass secret values as command arguments or environment variables. The
current `store` workflow is intentionally interactive. Non-interactive producer
and fixed-reference consumer profiles are roadmap items that require separate
policy and security review.
