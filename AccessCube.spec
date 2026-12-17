import sys
from PyInstaller.utils.win32 import versioninfo as vi

sys.path.insert(0, SPECPATH)
from version import VERSION

numbers = tuple(map(int, VERSION.split("."))) + (0,)
properties = {
    "FileDescription": "Access Cube",
    "FileVersion": VERSION,
    "InternalName": "AccessCube",
    "LegalCopyright": "Copyright 2026 Access Cube contributors",
    "OriginalFilename": "AccessCube.exe",
    "ProductName": "Access Cube",
    "ProductVersion": VERSION,
}
version_info = vi.VSVersionInfo(
    ffi=vi.FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        vi.StringFileInfo([vi.StringTable("040904B0", [
            vi.StringStruct(key, value) for key, value in properties.items()
        ])]),
        vi.VarFileInfo([vi.VarStruct("Translation", [1033, 1200])]),
    ],
)

a = Analysis(
    ['access_cube.py'],
    pathex=[],
    binaries=[('nvdaControllerClient.dll','.')],
    datas=[('lang/en.json','lang')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'matplotlib', 'pandas', 'pytest', 'IPython', 'tkinter', 'jax', 'cupy', 'numba', 'sphinx', 'PIL', 'sklearn', 'tensorflow'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AccessCube',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    version=version_info,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AccessCube',
)
