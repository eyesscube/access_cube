# Translating Access Cube

Each UTF-8 JSON file defines one language. Use a short filename such as en.json, id.json, pt-BR.json or fr.json. Use only letters A–Z, digits, hyphens and underscores in the language code. Access Cube discovers files at startup and whenever you apply a language.

1. Copy en.json and rename the copy. Set "_name" to the name users should see in the Language list.
2. Keep the keys on the left unchanged. Edit the quoted values on the right. The catalogs include visible labels, accessibility names, instructions, speech, diagnostic messages and confirmation prompts.
3. Keep the same placeholders, including format precision. For example, "Copied to {0}" can become "Disalin ke {0}". You may reorder placeholders. In "{0} {1} from {2} to {3}{4}", the values are preset, field, original value, new value and optional percentage. Keep \n for line breaks. Escape quotes as \" and backslashes as \\.
4. On Connection, use Apply language to refresh the list. Choose your new language and press Apply language again. The window reloads automatically with your edits intact. Use the same button to reload a file after editing it.
5. Check the controls in Simulator and try Test NVDA speech. Verify that the save confirmation still explains what will be written.

Missing, empty or incompatible values fall back to English in the packaged application. A file with invalid JSON may disappear from the list. The packaged application includes a private fallback copy of English in _internal. Edit the public lang folder only. Keep a backup of custom translations before installing an update.

Windows supplies native dialog buttons and system errors in its own language. Driver names, filenames, MIDI data and hardware identifiers come from external sources. Preset letters and file extensions stay the same in all languages.
