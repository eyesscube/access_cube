# USB MIDI protocol

See RESEARCH_STATUS.md for pinned sources. Primary evidence comes from CubeControl packages/cube-baby-protocol/src, packages/cube-baby-api/src/client.ts and test/fixtures/captures. Independent comparisons include parser.rs, protocol.py and the AC documentation.

## Wire format

F0 and F7 surround a least-significant-bit-first stream. Emit seven bits per MIDI byte, padding the last group with zeros to reach ceil(8N/7) septets. Decoded bytes start with 00 59, a command byte, LE24 content length, content and the bitwise complement of the content sum modulo 256. The header, command and length are excluded. The sum of content and checksum must equal 255 modulo 256.

The external vector F0 00 32 09 49 00 00 40 02 00 00 00 00 18 00 00 00 01 70 01 F7 decodes to 00 59 22 09 00 00 05 00 00 00 80 01 00 00 01 78. The captured volume write for 100 ends in 64 20 00 F7. Dropping its final zero breaks byte equality.

|Hex command|Evidence and use|
|---|---|
|11|Empty identity request. Capture 003 returns 19 padded name bytes and 8 metadata bytes.|
|12|Status in 003. Meaning uncertain. Never transmitted.|
|23|Read selector u8, address LE32 and size LE24. Replies echo those fields and append data.|
|22|Write with the same layout as a read response. Limited to approved preset operations.|
|00|One-byte acknowledgement. Memory writes in captures 004–020 receive 00.|
|21|Sector erase observed in 021. Never transmitted.|
|24|DSP register access observed in 021. Never transmitted.|

## Limitations

CubeControl labels positive ACK values as accepted. Capture 020 shows 00 followed by a correct bank read. Capture 021 shows 01 for registers and 00 for memory. This application requires 00 for memory writes and checks the bank independently. Other error meanings remain unresolved.

One worker serializes device transactions. Incoming fragments are queued, framed and checked against expected addresses and lengths. The 512-byte internal frame limit exceeds all requested replies. Incomplete messages fail explicitly. ACKs have no transaction ID, so identical late replies cannot always be distinguished. Writes are never retried automatically. A timeout triggers a bank read. That read can diagnose a connection but cannot verify live RAM.

[RtMidi](https://github.com/thestk/rtmidi/blob/master/RtMidi.h) documents limited WinMM buffers, commonly four 1024-byte buffers. Driver behavior varies. Sector reads follow client.ts using independent 113-byte requests and a final 28-byte request. Outgoing SysEx packets are never split.
