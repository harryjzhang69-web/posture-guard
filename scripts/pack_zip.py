# -*- coding: utf-8 -*-
"""把 dist/PostureGuard_v4.exe + 使用说明 一起打成发布 zip。

输出: ../releases/坐姿监督员_v{VERSION}.zip
内容:
  - PostureGuard_v4.exe
  - 使用说明_必看.txt
"""
import os, sys, shutil, zipfile, io
from pathlib import Path

# Windows 控制台用 GBK，强制 stdout 走 UTF-8 避免 emoji 报错
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent                # scripts/
PROJ = ROOT.parent                          # posture_guard/
EXE = ROOT / "dist" / "PostureGuard_v4.exe"
README = PROJ / "docs" / "使用说明_必看.txt"
RELEASE_DIR = PROJ / "releases"
RELEASE_DIR.mkdir(exist_ok=True)

VERSION = "4.2.2"
OUT = RELEASE_DIR / f"坐姿监督员_v{VERSION}.zip"

def main():
    print("=== 检查文件 ===")
    if not EXE.exists():
        print(f"  [X] exe 不存在: {EXE}")
        print("  -> 先跑 build_exe.bat 打包")
        sys.exit(1)
    print(f"  [OK] exe ({EXE.stat().st_size/1024/1024:.1f} MB)")

    if not README.exists():
        print(f"  [X] 使用说明不存在: {README}")
        sys.exit(1)
    print(f"  [OK] 使用说明 ({README.stat().st_size/1024:.1f} KB)")

    print(f"\n=== 打包 zip -> {OUT.name} ===")
    if OUT.exists():
        OUT.unlink()

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(EXE, arcname="PostureGuard_v4.exe")
        z.write(README, arcname="使用说明_必看.txt")

    sz = OUT.stat().st_size / 1024 / 1024
    print(f"  [OK] 输出: {OUT}  ({sz:.1f} MB)")
    print("\nDONE")

if __name__ == "__main__":
    main()
