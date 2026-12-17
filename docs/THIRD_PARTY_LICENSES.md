# Third-party notices

Access Cube uses the MIT license. See LICENSE. Captured vectors and the sample bank come from the MIT-licensed CubeControl project. Its original notice is in licenses/CubeControl.txt.

CubeControl App and cubebaby-editor use MIT. cuvave-midi, Omarchy Guitar Studio and NVDA were consulted as GPL technical references. Their GPL code was not copied. No repository-wide license was located for cuvave-app-2. Only interoperability facts were used. Research checkouts and proprietary vendor executables are excluded from distribution.

The application uses CPython (PSF), wxPython and wxWidgets (wxWindows Library Licence), python-rtmidi and RtMidi (permissive licenses), NumPy and SciPy (BSD and bundled numerical library notices), and the PyInstaller bootloader under its distribution exception. See licenses for installed notices. Microsoft runtime components are subject to Microsoft's redistribution terms. Review dependencies when changing the build environment.

## NVDA Controller Client

Access Cube dynamically loads the unmodified x64 nvdaControllerClient.dll from the application directory or _internal in a packaged build. NV Access distributes version 2026.3.2 under LGPL 2.1. See licenses/NVDAController.txt. Users can replace this DLL with a compatible library. The application works without it. NVDA itself is not bundled.

[Official download](https://download.nvaccess.org/releases/2026.3.2/nvda_2026.3.2_controllerClient.zip) and [release source](https://github.com/nvaccess/nvda/tree/4bdd1e4cacb85f9c9d04bcfd465341abaa53cd42). The x64 DLL SHA256 is 41160C1A1B2CF753D9FA51075EEF9DA0CA48415D59B1D0015AFFE5FCEA42285C.
