@echo off
cd /d c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard\scripts
py -m PyInstaller ^
  --name PostureGuard_v4 ^
  --onefile --noconsole ^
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
  ..\src\main.py > c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard\releases\build_v4.2.log 2>&1
echo BUILD_DONE_EXITCODE=%ERRORLEVEL% >> c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard\releases\build_v4.2.log
