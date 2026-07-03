@echo off
REM 等 PyInstaller 完成后跑这个，自动打包 zip 并复制到桌面
cd /d c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard

if not exist scripts\dist\PostureGuard_v4.exe (
  echo ERROR: scripts\dist\PostureGuard_v4.exe not found - PyInstaller not done yet
  exit /b 1
)

if exist _pkg_v4.2.0 rd /s /q _pkg_v4.2.0
mkdir _pkg_v4.2.0

copy /Y scripts\dist\PostureGuard_v4.exe "_pkg_v4.2.0\坐姿监督员.exe" >nul
if exist 使用说明_必看.md copy /Y 使用说明_必看.md "_pkg_v4.2.0\使用说明_必看.md" >nul

powershell -NoProfile -Command "Compress-Archive -Path '_pkg_v4.2.0\*' -DestinationPath 'releases\坐姿监督员_v4.2.0.zip' -Force"
copy /Y "releases\坐姿监督员_v4.2.0.zip" "%USERPROFILE%\Desktop\" >nul

echo === DONE ===
dir releases\坐姿监督员_v4.2.0.zip
dir "%USERPROFILE%\Desktop\坐姿监督员_v4.2.0.zip"
