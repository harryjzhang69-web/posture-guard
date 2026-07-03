@echo off
cd /d %~dp0
py -m PyInstaller --clean --noconfirm PostureGuard_v4.spec > _build.log 2>&1
echo BUILD_EXIT=%errorlevel%
