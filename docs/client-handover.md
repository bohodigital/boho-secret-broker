# Client handover guide

## Status in version 0.2.0

Boho Secret Broker can provide a tightly restricted SSH transfer identity, but
version 0.2.0 does not yet provide automatic expiration, single-use grants,
quarantine receipts, or promotion.

Do not describe the current release as a complete temporary client-intake
system. The pattern below is suitable only when an administrator manually
creates, monitors, and removes an isolated identity.

## Safe current pattern

### 1. Isolate the receiver

Use a dedicated account or, preferably, a separate intake host. It must not have
access to another broker vault, production application directories, deployment
credentials, service control, or administrative groups.

### 2. Create a dedicated client identity

The client's private key must be generated on the client device. Receive only
the public key or use the enrollment command while the client controls the
machine.

Never generate a client private key on the server and send it through email or
chat.

### 3. Restrict the requested data

Prepare one value-free manifest with only the fields required for the handover.
Use neutral references and labels. Do not expose internal host paths or service
topology.

For files, configure only a staging target owned by the isolated intake account.
Do not map a client identity directly to a production destination.

### 4. Test with dummy content

Verify that:

- `probe` succeeds;
- a shell fails;
- SCP and SFTP fail;
- forwarding fails;
- an unknown target fails;
- an oversized file fails; and
- logs contain metadata only.

### 5. Perform the handover

The client runs the normal `store` or `put-file` command. The operator confirms a
successful sanitized response and inspects only metadata on the receiver.

### 6. Revoke immediately

Remove the dedicated forced-command key from `authorized_keys` as soon as the
handover is complete. Confirm that the same identity can no longer probe the
receiver.

### 7. Promote separately

Validate the staged payload and move it through a separate administrative
process. The intake identity must not perform promotion.

## Planned handover mode

The planned implementation will add:

- signed value-free invitation bundles;
- client-local key generation;
- expiring grants;
- single-use consumption enforced by an atomic registry;
- quarantine-only storage;
- opaque receipt IDs;
- explicit approve, reject, and promote states;
- a separately privileged promoter; and
- automatic expiration and cleanup.

Recurring and handover modes will share the OpenSSH transport and receiver
validation core but run with different accounts and policies.
