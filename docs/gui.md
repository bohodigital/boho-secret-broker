# Desktop GUI

The Boho Secret Broker desktop client is a cross-platform Python/Tk interface
over the same validated client functions used by the CLI. It does not introduce
a second transport, receiver, storage format, or logging path.

## Preview safely

Run the interface with public dummy data and no broker configuration:

```bash
boho-secret-broker-gui --demo
```

Demo mode cannot contact a receiver and does not write broker logs. Store and
file actions validate public dummy input and return an offline demonstration
result. It is suitable for evaluation and documentation.

On a new installation with no broker configuration, launching the GUI without
arguments also opens this offline preview. Once a private configuration exists,
normal launch selects the configured `default` profile.

Choose the initial screen when demonstrating a specific capability:

```bash
boho-secret-broker-gui --demo --view store
boho-secret-broker-gui --demo --view file
boho-secret-broker-gui --demo --view connection
```

## Normal operation

The GUI uses the same private configuration and host profiles as the CLI:

```bash
boho-secret-broker-gui --host-profile production
```

Open a reviewed, value-free manifest immediately:

```bash
boho-secret-broker-gui \
  --host-profile production \
  --manifest ./request.json \
  --view store
```

Tk must be available in the Python installation. Windows and macOS installers
normally include it. Linux distributions may package Tk separately, commonly
as `python3-tk`.

## Screens

- **Overview** shows the active profile, transport, and available operations.
- **Store a secret** loads a value-free manifest, renders its fields, masks
  secret inputs, and performs the existing protocol-v1 `store` action.
- **Send a small file** sends a local file to a host-controlled target alias
  using the existing checksummed `put_file` action.
- **Connection** shows and probes the configured forced-command SSH path.

The GUI does not expose shell commands, receiver paths, secret retrieval,
service restarts, or unrestricted SCP/SFTP.

## Secret handling

- Secret fields use masked entry controls.
- Values are not placed in command arguments or configuration.
- Normal network actions call the existing client transport, which logs metadata
  only and suppresses raw SSH output.
- Successful normal record submission clears the form values.
- File cards display only the selected filename, not its parent path.
- Overwrite remains explicit and is passed through the existing receiver policy.

As with the CLI, values necessarily exist briefly in process memory. The GUI
does not claim protection from a compromised endpoint, administrator, debugger,
or malicious process running as the same user.

## Current product boundary

The interface represents capabilities implemented today: receiver probe,
encrypted record storage, and policy-targeted small-file delivery. Expiring
client grants, quarantine, receipts, and approval-based promotion remain roadmap
items and are not presented as active controls.

## Headless screenshots

The repository includes a Linux/Xvfb capture harness that renders the offline
demo inside an isolated virtual display. It does not read or control the user's
desktop, and demo mode cannot contact a receiver:

```bash
scripts/capture_gui_headless.sh artifacts/gui
```

The harness requires `python3-tk`, `xvfb`, `xdotool`, and ImageMagick. The
manually dispatched `Headless GUI screenshots` workflow installs those tools in
an ephemeral GitHub Actions runner and returns the four PNG files as a temporary
workflow artifact. It has read-only repository permissions and receives no
secrets.
