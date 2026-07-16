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

### Overview

![Desktop overview with transfer operations and connection status](images/boho-secret-broker-overview.png)

The overview keeps the two transfer operations and active connection posture in
one place. The mosaic is a compact product mark, not a separate control.

### Store a secret

![Masked secret form driven by a value-free manifest](images/boho-secret-broker-store.png)

The form is generated from a reviewed, value-free manifest. Secret inputs are
masked, overwrite remains explicit, and the existing protocol-v1 `store` action
performs the transfer.

### Send a small file

![Small file transfer using a receiver-controlled target alias](images/boho-secret-broker-file.png)

The client selects a local file and an approved target alias. It never chooses
or displays a receiver path. The receiver resolves the alias, checks the size,
format, checksum, and overwrite policy, then performs the atomic write.

### Connection

![Connection screen showing the fixed SSH trust boundaries](images/boho-secret-broker-connection.png)

The connection view exposes the four implemented boundaries: pinned host
identity, dedicated client identity, forced server command, and metadata-only
audit output.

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

The screenshots above come from the real Tk application, not a mockup. The
repository includes a reusable Linux/Xvfb harness that renders the offline demo
inside an isolated virtual display. It does not read or control the user's
desktop, and demo mode cannot contact a receiver.

### Local Linux capture

Install the display-only dependencies. Debian and Ubuntu use:

```bash
sudo apt-get install python3-tk xvfb xdotool imagemagick
```

Install the project, then run:

```bash
python -m pip install --no-deps .
scripts/capture_gui_headless.sh artifacts/gui
```

The harness performs the following bounded sequence:

1. Starts one 1400×900 Xvfb display with TCP listening disabled.
2. Launches each GUI view using `--demo`, one process at a time.
3. Locates only the visible `Boho Secret Broker` window on that display.
4. Captures that window to a metadata-stripped PNG.
5. Terminates the GUI and virtual display through a shell cleanup trap.

The output directory receives `overview`, `store`, `file`, and `connection`
PNGs. Demo values use `example.*` identifiers and the demo controller cannot
call the SSH transport.

### GitHub Actions capture

Open **Actions → Headless GUI screenshots → Run workflow**. The manually
dispatched workflow installs the same tools in an ephemeral Ubuntu runner and
returns the four PNG files as the temporary `boho-secret-broker-gui` artifact.
The job has read-only repository permissions, receives no secrets, and retains
the artifact for seven days.

### Reusing the pattern

For another Tk project, copy the shell harness and change three values:

- the module and arguments used to launch the application;
- the title matched by `xdotool search`; and
- the list of views passed to `capture_view`.

Keep the application in an offline or fixture-backed mode, disable X11 TCP,
capture a specific window rather than the root display, strip PNG metadata, and
always terminate child processes in a trap.
