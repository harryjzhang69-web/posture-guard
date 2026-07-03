# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec - PostureGuard v3.1（养成系桌宠版）
入口：../src/main.py
桌宠子包 pet/ 必须能被打入（用 --paths ../src + hidden-import）。
PNG 美术资源通过 datas 显式加入。
"""
import os
from PyInstaller.utils.hooks import collect_all

# 相对 spec 文件所在目录（scripts/）的路径
HERE = os.path.dirname(os.path.abspath(SPEC))
SRC  = os.path.normpath(os.path.join(HERE, "..", "src"))
ASSETS_DIR = os.path.join(SRC, "pet", "assets")

datas = []
binaries = []
hiddenimports = [
    'winotify', 'cv2', 'numpy',
    'pystray._win32', 'PIL._tkinter_finder',
    'pet', 'pet.pet_state', 'pet.pet_window', 'pet.pet_picker',
]

# 第三方大库整包收
for pkg in ('mediapipe', 'google.protobuf', 'matplotlib'):
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h

# 桌宠 assets 整目录打入（即使是空目录也要保留，便于后期热替换 PNG）
if os.path.isdir(ASSETS_DIR):
    for root, _dirs, files in os.walk(ASSETS_DIR):
        for f in files:
            full = os.path.join(root, f)
            # arcname 形如 pet/assets/cat/calm.png
            rel = os.path.relpath(full, SRC)
            datas.append((full, os.path.dirname(rel)))


a = Analysis(
    [os.path.join(SRC, 'main.py')],
    pathex=[SRC],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

splash = Splash(
    'splash.png',
    binaries=a.binaries,
    datas=a.datas,
    text_pos=None,
    text_size=12,
    minify_script=True,
    always_on_top=True,
)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    splash,
    splash.binaries,
    [],
    name='PostureGuard_v3',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)
