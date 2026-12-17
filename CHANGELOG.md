# Access Cube release notes

## 1.0.0 · 17 December 2026

Access Cube 1.0.0 is a portable Windows x64 preset editor for the Cube Baby Guitar with chip ID 0x4F06.

- Edit A, B and C with separate undo and redo histories. Compare values and export individual presets or full banks.
- Preview live changes over USB MIDI. Permanent saves require confirmation, a backup and a full bank comparison after writing.
- Use native keyboard controls, F6 status and optional NVDA result announcements.
- Switch between English and Indonesian without losing edits or reconnecting the pedal. Custom translations live in the lang folder.
- Practice in the simulator, inspect MIDI diagnostics, convert mono WAV files and export supported raw IR sectors.

### Known limitations

The active hardware preset and firmware version are unknown. The saved bank is readable, but live RAM cannot be independently verified. IR writing is disabled. AC, Bass and unrecognized devices cannot receive preset writes. The Windows executable is unsigned.

### Updating from a development build

Extract the release to a new folder. Keep your own preset files and custom translations. Application preferences and backups remain under %LOCALAPPDATA%\Access Cube. Avoid running two copies against the same MIDI ports.
