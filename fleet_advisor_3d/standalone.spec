# Standalone GPL-3.0-or-later desktop report analyzer; deliberately does not bundle Pyfa fit code.
from pathlib import Path

root = Path(SPECPATH).resolve().parent
fixtures = root / "fleet_advisor_3d" / "fixtures"

a = Analysis(
    [str(root / "fleet_advisor_3d" / "standalone.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(fixtures / "offline-zkb.json"), "fleet_advisor_3d/fixtures"),
        (str(fixtures / "offline-evetools.json"), "fleet_advisor_3d/fixtures"),
        (str(root / "LICENSE"), "."),
        (str(root / "fleet_advisor_3d" / "CREDITS.md"), "."),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SomRa-Battle-Desk",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
