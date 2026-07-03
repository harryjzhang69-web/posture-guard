@echo off
chcp 65001 > nul
cd /d c:\Users\Harryjzhang\CodeBuddy\Claw\posture_guard

set PY=C:\Users\Harryjzhang\AppData\Local\Programs\Python\Python39\python.exe

echo === START %DATE% %TIME% === > _pack.log
"%PY%" _pack_helper.py >> _pack.log 2>&1
echo exit: %ERRORLEVEL% >> _pack.log
echo === END %DATE% %TIME% === >> _pack.log
