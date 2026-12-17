# Research status

The following shallow checkouts were inspected on 17 December 2026. Git used the OpenSSL backend after Schannel credential initialization failed. The research directory is separate from the distribution.

|Reference|Commit|Evidence|
|---|---|---|
|[MrGariZack/cubecontrol](https://github.com/MrGariZack/cubecontrol/tree/5dc17c7e4edb48a027c1bbfbeb994cb0e4564d97)|5dc17c7e4edb48a027c1bbfbeb994cb0e4564d97|Protocol, client, tests and captures 003-021|
|[MrGariZack/cubecontrol-app](https://github.com/MrGariZack/cubecontrol-app/tree/94bb0d11d4433c0e7747fa468949a49a8cadfd2a)|94bb0d11d4433c0e7747fa468949a49a8cadfd2a|deviceBridge.ts and saveSlot|
|[pferreir/cuvave-midi](https://github.com/pferreir/cuvave-midi/tree/1ec042829751a9f32e3692612ef7b734531e2e0c)|1ec042829751a9f32e3692612ef7b734531e2e0c|parser.rs and checksum|
|[thiagotg30-blip/cuvave-app-2](https://github.com/thiagotg30-blip/cuvave-app-2/tree/5035721f3e5694971935b497b63a5098c487e755)|5035721f3e5694971935b497b63a5098c487e755|protocol.py|
|[walbertfreitas/cubebaby-editor](https://github.com/walbertfreitas/cubebaby-editor/tree/9c616d957901151989c22939c5f9966b9f4b6e1f)|9c616d957901151989c22939c5f9966b9f4b6e1f|docs/PROTOCOL.md and AC identity|
|[Pa1loh/omarchy-guitar-studio](https://github.com/Pa1loh/omarchy-guitar-studio/tree/980fa82b6d80795c91ec197ac98995ea5f1ed43f)|980fa82b6d80795c91ec197ac98995ea5f1ed43f|variants.py, pedal.py and the write-only RAM report in livestate.py|
|[nvaccess/nvda](https://github.com/nvaccess/nvda/tree/a131979c82f6d2c959e63b4b618879317ff6b3e8)|a131979c82f6d2c959e63b4b618879317ff6b3e8|Windows accessibility events and controller documentation|

Additional references include [Pedro's reverse engineering notes](https://garden.turbofish.cc/notes/Reverse-engineering-the-Cuvave-Cube-Baby), [wxPython](https://docs.wxpython.org/wx.Window.html) and [python-rtmidi](https://spotlightkid.github.io/python-rtmidi/rtmidi.html). These pages did not identify a Git revision.

Tests re-encoded all 584 captured JSONL frames byte for byte. Transaction replay combines startup messages and a recorded write/ACK pair. Automated tests used no physical MIDI output. For unresolved details see MEMORY_MAP.md and PROTOCOL_RESEARCH.md.
