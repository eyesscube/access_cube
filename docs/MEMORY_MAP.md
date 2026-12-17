# Guitar profile 0x4F06

Capture 003 reads 20 bytes at selector 0, address 0x2100. The observed LE32 words are 1, 0x4F06, 0x30000, 0x60000 and 0x69000. Only the chip identifier and IR base are used. Firmware version remains unknown.

Selector 5, address 0 holds 48 bytes. Presets A, B and C start at offsets 0, 16 and 32. Add 0x80000000 to the absolute offset for live writes. The following unsigned byte fields start at zero and follow CubeControl live.ts and preset.ts.

|Offset|Field|Maximum|
|---|---|---|
|0|Amplifier|8|
|1|Gain|7|
|2|Tone|15|
|3|Reverb|15|
|4|Delay feedback|127|
|5|Volume|127|
|6|Delay time|31|
|7|Delay mix|118|
|8|Modulation|15|
|9|Cabinet|8|
|10|IR enabled|1|
|11|Delay enabled|1|
|12|Tone enabled|1|
|13–15|Unknown|Preserved|

Modulation uses 0–6 for chorus, 7–8 for off and 9–15 for phaser. Intensity is displayed as distance from the center. Physical units, commercial names, cabinet endpoints, firmware differences and any global settings in the remaining bytes are unresolved. There is no evidence of packed flags in named fields. Selecting a slot does not activate it. The three live slot offsets are documented in live.ts experiments 037 and 038. Those captures were absent from the checkout.

## Saving

Capture 020 and deviceBridge.ts support a complete bank write without erase. Verify identity, read the bank, back up all 48 bytes, merge changed fields, ask for confirmation, recheck identity, bank and backup, write the full bank and compare all bytes after reading it back. No extra commit is sent. Read-back alone cannot establish persistence across power loss.

## Impulse responses

Capture 021 and ir.ts distinguish 512 mono float32 LE samples at 48000 Hz (2048 bytes), a live block prefixed by a distance float (2052 bytes) and a primary ROM image with 8 metadata bytes (2056 bytes). A full 4096-byte sector can hold 1022 floats after the header. The unused portion cannot be assumed empty. Sources differ on the meaning of the volume or distance float.

Selector 0 uses base 0x69000 plus sector index 0–7 times 4096. Raw export preserves the complete sector. The RAM capture uses selector 4, flag 0x764, data 0x768, 128-byte chunks and register operations. Register acknowledgement semantics and recovery from interruption are unresolved. The ROM upload capture covers one target and does not verify full recovery for every slot. Both write paths remain disabled. Local conversion uses polyphase resampling, trimming and zero padding without peak normalization.
