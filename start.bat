@echo off
setlocal
cd /d "%~dp0"
set "DATA=%LOCALAPPDATA%\asystent-kulinarny"
set "PY=%DATA%\venv\Scripts\python.exe"

if not exist "%DATA%" mkdir "%DATA%"
if not exist "%PY%" python -m venv "%DATA%\venv"
"%PY%" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 echo Nie udalo sie sprawdzic bibliotek. Proba uruchomienia bez aktualizacji.

if not exist "%DATA%\.env" copy ".env.example" "%DATA%\.env" >nul
findstr /r /c:"^GROQ_API_KEY=..*" "%DATA%\.env" >nul
if errorlevel 1 (
  echo Wklej klucz Groq po GROQ_API_KEY=, zapisz plik i zamknij Notatnik.
  notepad "%DATA%\.env"
)

start "" cmd /c "timeout /t 3 >nul & start http://localhost:8000"
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
pause
