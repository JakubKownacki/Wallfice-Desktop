@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto :pythonerror
)
if not exist ".venv\wallfice-1.2.0.ready" (
  ".venv\Scripts\python.exe" -m pip install -e .
  if errorlevel 1 goto :installerror
  type nul > ".venv\wallfice-1.2.0.ready"
)
echo Przygotowuje grafiki i modele napisow PL i EN. Pierwsze pobranie modeli to ok. 329 MB.
".venv\Scripts\python.exe" tools\prepare.py --models-only
if errorlevel 1 goto :installerror
".venv\Scripts\python.exe" scripts\windows\demo_data.py
if errorlevel 1 goto :installerror
".venv\Scripts\python.exe" -m wallfice
if errorlevel 1 goto :runerror
exit /b 0
:pythonerror
echo Zainstaluj Python 3.12 x64 z python.org. Potem ponownie otworz ten plik.
goto :failed
:installerror
echo Sprawdz internet i ponow uruchomienie, aby dokonczyc instalacje.
goto :failed
:runerror
echo Nie udalo sie uruchomic programu. Informacja o bledzie jest powyzej.
:failed
pause
exit /b 1
