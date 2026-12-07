# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec of Manga Panel Extractor, build with: python scripts/build.py
# Resources keep their source layout inside the bundle, see app.core.utils.resource_path
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("app/gui/resources/icons/icon.ico", "app/gui/resources/icons"),
    ("app/core/resources/best.pt", "app/core/resources"),
]
# yolov5 adds its own directory to sys.path and imports `models.yolo` from there,
# and the checkpoint is pickled against those module names, so the sources must exist on disk
datas += collect_data_files("yolov5", include_py_files=True)

hiddenimports = collect_submodules("yolov5")
# torchvision >= 0.29 renamed its native extensions to _C_stable and image_stable, which the
# PyInstaller hooks do not know yet: without them torchvision::nms is missing and AI mode crashes
hiddenimports += ["torchvision._C_stable", "torchvision.image_stable"]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tensorboard", "tensorflow"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MangaPanelExtractor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="app/gui/resources/icons/icon.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MangaPanelExtractor",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="MangaPanelExtractor.app",
        icon="app/gui/resources/icons/icon.ico",
        bundle_identifier="io.github.adenzu.mangapanelextractor",
    )
