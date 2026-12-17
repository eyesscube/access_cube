# Device compatibility

|Device|Support|
|---|---|
|Guitar 0x4F06|Requires the exact identity from capture 003 and a valid 48-byte bank. Supports reading, live edits, verified bank saves and experimental sector export.|
|AC 0x4FCE|Identification only if the identity matches. The Guitar profile is never applied.|
|Bass, other firmware or unknown chips|Identification only. Writes are blocked.|
|Simulator|Synthetic RAM and acknowledgements with a sample bank based on captured bytes. No audio or physical IR sectors.|

The name SINCO-CubeBaby and USB ID 301A:5555 are shared by multiple devices. Select the input and output for the same pedal. Disconnect other similar devices first. MIDI identity cannot distinguish individual units or guarantee correct virtual port routing. Keep cables connected during operations.

The user reported working controls on a physical Guitar pedal and successful NVDA speech on previous builds. Automated Windows x64 testing covers port enumeration, simulated transactions and interface behavior. It does not verify every firmware, Windows version or NVDA configuration.

If the driver disconnects or reports a busy port, close other MIDI applications, disconnect in Access Cube, scan again and read the bank before retrying. Test one small change at a time. Back up before testing permanent saves and confirm the values again after a power cycle.
