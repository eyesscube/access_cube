# Access Cube 1.0.0

Access Cube is a keyboard-accessible Windows x64 editor for the M-VAVE / CUVAVE Cube Baby Guitar. The pedal processes the sound. The simulator lets you practice editing without sending MIDI or producing audio.

## Start the application

Extract the entire ZIP. Open the **access_cube** folder and run **AccessCube.exe** directly. Python is not required. Keep the lang and _internal folders beside the executable. The executable is unsigned.

For changes in this version, see [the release notes](CHANGELOG.md). To check the version in the application, open **Connection** and choose **About Access Cube**.

## Choose a language

English is the default. Open **Connection**, select **Language** and press **Apply language**. Access Cube rebuilds the window automatically and returns focus to the language choice. It keeps the MIDI connection open. The selection is stored in %LOCALAPPDATA%\Access Cube\language.txt.

During the change, Access Cube briefly stores the editor state in a temporary file. It restores unsaved edits, undo and redo history, the selected preset, port choices, live mode and pending edits. The temporary file closes and is deleted automatically. Applying a language never saves a bank to the pedal. Previously queued live edits continue normally. If switching fails, the previous window stays open. This temporary snapshot does not replace a backup and is not used on ordinary startup.

To edit labels, save your changes in lang\en.json and press **Apply language** again. To add a language, copy en.json to a new file such as fr.json, set _name, translate the values, and apply the current language to refresh the list. Select the new language and apply it. See [the translation guide](lang/README.md).

## First session

1. Try **Simulator** on the Connection page. Press F6 to focus the status line. Use Tab and Shift+Tab to move between controls. Use Ctrl+Tab inside the notebook to switch pages.
2. On **Editor**, select A, B or C. This selects the editing slot. The active hardware preset is unknown. Enter numbers directly or use the arrow keys. Modulation shows the raw value and its position in the chorus, off or phaser range. Delay time is a raw value.
3. Use **Undo** or **Redo** for the selected slot. An edit originally made offline stays local when undone. For a live edit, undo sends the previous value only while live editing is enabled.
4. On **Presets and files**, compare edits, view percentages or export a file. A .preset contains 16 raw bytes. A .bank contains 48. Import and restore show a preview and preserve unknown destination bytes. Copy, import and revert turn off live editing. Reading from the device replaces the requested data and clears the history.
5. Disconnect the simulator. Close CubeSuite, connect your pedal by USB and scan the ports. Select both ports for the same pedal. Generic names such as USB-Midi require manual selection. Choose **Connect**, check the status, then use **Back up device bank** before editing.
6. Enable **Send edits to live RAM** for temporary changes. Rapid edits are grouped over 280 ms. **Restore live values** sends the initial saved bank values for fields touched during this connection. The pedal's original live values cannot be read reliably.
7. **Save changes permanently** applies pending edits across A, B and C. Review the changes and backup location before confirming. Automatic backups are stored in %LOCALAPPDATA%\Access Cube\Backups. Keep the pedal connected until verification finishes. If interrupted, reconnect and read the bank before deciding what to do next.
8. **Cabinet IR** previews sample data and converts mono WAV files locally. Supported devices can export a raw IR sector. IR writes, firmware operations and audio playback are unavailable.

## NVDA and keyboard access

Native wxPython controls expose labels, values, choices and dialogs. **Announce operation results with NVDA** adds brief messages for results outside the current focus, including connection, undo, copy, backup and export. It does not repeat numeric edits or individual RAM acknowledgements. The preference is saved. **Test NVDA speech** explicitly tests the optional controller DLL. If it reports error 1722, check that NVDA is running in the same desktop session. F6 remains available without the DLL.

## Troubleshooting and verification

Open **MIDI diagnostics** for the selected ports and transaction log. See [device compatibility](docs/DEVICE_COMPATIBILITY.md) for limits. User reports confirm basic operation on a Guitar pedal and successful speech testing on an earlier build. Automated tests do not establish hardware compatibility or spoken output on your computer.

## Build a Windows release

1. Extract the source ZIP to a writable folder. Install 64-bit Python 3.12 for Windows with pip and the Python launcher.
2. Run **Build_Release.bat**. The first run needs internet access if the pinned dependencies are missing. The builder creates a local .venv when needed. It runs the tests, builds the executable with PyInstaller, checks the packaged simulator, and verifies both ZIP archives.
3. Open **releases\v1.0.0**. The **access_cube** folder contains the portable application. The **source** folder contains the project files for GitHub. Each folder has a matching ZIP and SHA-256 checksum beside it.
4. Publish the contents of **source** at the repository root. Attach the Windows x64 ZIP and its checksum to the GitHub release. Keep generated builds, personal presets and virtual environments outside the repository.

For a new version, edit VERSION in version.py, update the release notes and README, then run the builder. Rebuilding the same version creates a numbered folder and leaves earlier builds intact. Use Build_Release.bat --no-pause in automation. If a build fails, inspect the first error in the console. The previous successful build remains available.

To check an archive in PowerShell, run the following in its release folder. Compare the hash with the corresponding .sha256 file.

    Get-FileHash .\AccessCube-v1.0.0-Windows-x64.zip -Algorithm SHA256

## Development

Run **Start_Access_Cube.bat** from the source folder to start the editor with .venv. It creates the environment and installs missing dependencies on first use. For manual development, use Python 3.12 x64.

    python -m pip install -r requirements.txt
    python -m unittest -v
    python access_cube.py
    python access_cube.py --smoke-test

The smoke test uses a simulator and writes smoke-result.txt in the working directory. The optional full capture test requires the CubeControl checkout listed in [research status](docs/RESEARCH_STATUS.md) under research/cubecontrol. The source ZIP contains the independent golden vectors. See [third-party notices](docs/THIRD_PARTY_LICENSES.md) for licenses.

## License

Access Cube is open source under the [MIT License](LICENSE). Keep the copyright and permission notice in copies or substantial portions of this project. Third-party components retain their own licenses. See [third-party notices](docs/THIRD_PARTY_LICENSES.md) and [license texts](licenses/).
