# Changelog

All notable public changes are recorded here.

## Unreleased

### Added

- Cross-platform Tk desktop GUI backed by the existing audited client functions.
- Offline demo mode using public dummy data with no network or broker logging.
- Overview, secret-record, managed-file, and connection screens.
- GUI payload-model regression tests and public usage documentation.
- Isolated Xvfb screenshot harness and manually dispatched CI artifact workflow.

## 0.2.0 - 2026-07-14

### Added

- Plain-language product overview and complete quick start.
- Documentation index, architecture, workflow, installation, recurring broker,
  client handover, operations, and roadmap guides.
- Shared protocol-v1 parsing and validation module.
- Shared managed-file policy normalization and content validation module.
- Protocol and policy regression tests.
- Public documentation and examples in the source distribution.

### Changed

- Receiver now delegates protocol and pure policy validation to shared modules.
- Documentation distinguishes implemented recurring operation from planned
  expiring client-intake grants and quarantine.

### Compatibility

- Protocol version 1 is unchanged.
- Existing CLI commands, receiver actions, environment variables, record format,
  and managed-file policy format remain unchanged.

## 0.1.0 - 2026-07-13

- Initial public alpha release.
