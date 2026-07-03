@echo off
chcp 65001 >nul
echo ========================================
echo  Posture Guard v4.0 - 打包 EXE（养成系桌宠 + 动画补丁版）
echo ========================================
echo.

cd /d "%~dp0"

REM 清理上次打包结果
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

REM 准备 splash 启动图（不存在就生成）
if not exist splash.png (
    echo [0/4] 生成 splash 启动图...
    py make_splash.py || (echo splash 生成失败 & pause & exit /b 1)
)

REM 确保桌宠 PNG 资源齐全（缺失时自动生成占位图，已存在的不会被覆盖）
if not exist "..\src\pet\assets\cat\calm.png" (
    echo [0/4] 生成桌宠占位 PNG（首次打包）...
    py gen_placeholder_arts.py || (echo 桌宠占位图生成失败 & pause & exit /b 1)
)

echo [1/2] 调用 PyInstaller 打包（入口 ..\src\main.py，含 pet 子包 + assets）...
echo.

py -m PyInstaller ^
    --name PostureGuard_v4 ^
    --onefile ^
    --noconsole ^
    --icon icon.ico ^
    --splash splash.png ^
    --paths ..\src ^
    --add-data "..\src\pet\assets;pet\assets" ^
    --collect-all mediapipe ^
    --collect-all google.protobuf ^
    --collect-all matplotlib ^
    --hidden-import winotify ^
    --hidden-import cv2 ^
    --hidden-import numpy ^
    --hidden-import pystray._win32 ^
    --hidden-import PIL._tkinter_finder ^
    --hidden-import pet ^
    --hidden-import pet.pet_state ^
    --hidden-import pet.pet_window ^
    --hidden-import pet.pet_picker ^
    ..\src\main.py

if errorlevel 1 (
    echo.
    echo [失败] 打包出错，看上面的报错信息
    pause
    exit /b 1
)

echo.
echo ========================================
echo  打包完成！
echo  EXE 路径: %CD%\dist\PostureGuard_v4.exe
echo  双击后会先看到绿色 "加载中" 小窗，10-30 秒后弹出主程序
echo  v4.0 新增：呼吸/眨眼/歪头/看鼠标/气泡 typewriter 5 项动画
echo ========================================
echo.
pause
