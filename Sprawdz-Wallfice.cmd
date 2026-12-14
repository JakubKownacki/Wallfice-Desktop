@echo off
setlocal
cd /d "%~dp0"
"runtime\python.exe" -B "scripts\windows\test_release.py"
if errorlevel 1 (echo Test nie powiodl sie. Sprawdz komunikat powyzej.) else (echo Test zakonczony pomyslnie.)
pause
