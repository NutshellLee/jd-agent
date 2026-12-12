@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYEXE=python
if exist "D:\Python310\python.exe" set PYEXE=D:\Python310\python.exe
%PYEXE% -X utf8 scripts\chat.py
pause
