# Changelog

## [1.1.1] – 2027-01-01

### Changed
- Replaced `brand/icon.png` and `brand/icon@2x.png` with the new IOTAVX logo: transparent background, diagonal white/red split bar without lettering, official IOTAVX red `#FF3235`.
- Added `brand/logo.png` and `brand/logo@2x.png`.

## [1.1.0] – 2026-12-31

### Changed
- Migrated serial communication from synchronous `pyserial` to asynchronous `serialx` with a persistent reader task, serialized command lock and automatic reconnection with exponential backoff.
- Serial parameters are now set explicitly (9600 baud, 8 data bits, no parity, 1 stop bit).
- Commands update mute, source, sound mode, volume and dimmer optimistically; power state remains based on real `DIM` heartbeats with a 30-second stale timeout.
- Services `send_command`, `set_dimmer` and `navigate_menu` are registered globally and support an optional `config_entry_id`.
- Options flow uses the modern `OptionsFlowWithReload` pattern; added a reconfigure flow to change the serial port.
- Config flow uses `SerialPortSelector`, allowing local ports and manual `socket://` URLs.
- Added `PARALLEL_UPDATES = 1` to all entity platforms and shared entity base in `entity.py`.
- Entity translations added for German and English names; existing unique IDs remain unchanged.

### Fixed
- Serial read/write concurrency could mix command responses and heartbeats.
- Serial errors now reset connection state and trigger coordinator `UpdateFailed`; setup raises `ConfigEntryNotReady` when the device cannot be reached.
- Coordinator is explicitly bound to the config entry and shuts down cleanly.
- `diagnostics.py` no longer awaits a synchronous status method.
- Volume slider rollback, source/mode reset, dimmer state and connection status sensor availability issues fixed.
- `set_dimmer` and `navigate_menu` are now implemented instead of only declared.
- `ConfigEntry` runtime data is used instead of `hass.data`.

### Documentation
- README and examples updated to match the actually implemented entities and services.
- Removed documentation for the unimplemented `remote`, `button` and center/sub/surround trim entities.
- Updated minimum Home Assistant version to 2026.12 and documented the `serialx` requirement.

## [1.0.0] – 2026-03-22

### Added
- Initial release
- **Media Player** entity: power, volume (set/step/mute), source selection (12 inputs), sound mode selection (5 modes)
- **Remote** entity: OSD menu navigation with 12 button commands + raw RS-232 passthrough
- **Number** entities: display dimmer (0–10), center/sub/surround trim
- **Button** entities: menu, source up/down, mode up/down, system reset
- **Sensor** entities: connection status (diagnostic), current source, current sound mode
- **Switch** entity: mute toggle
- **Services**: `send_command`, `set_dimmer`, `navigate_menu`
- **DataUpdateCoordinator** for centralised polling
- **Config Flow** with serial port detection
- **Options Flow** for configurable polling interval (5–120s)
- **Diagnostics** support for debug data export
- **Automatic reconnection** with exponential backoff (3 attempts)
- **Command logging** (last 50 commands stored for diagnostics)
- **Network serial bridge** support via `socket://host:port`
- **HACS** compatible with GitHub Actions CI validation
- **Translations**: German (de), English (en)
- **Example automations** and **Lovelace dashboard** card
- **RS-232 command reference** documentation
