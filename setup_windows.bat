@echo off
REM One-time setup: virtual environment, core dependencies, then optional vector search.
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
if errorlevel 1 (
  echo Core install failed. Fix the error above and run this file again.
  pause
  exit /b 1
)
if not exist .env copy .env.example .env
echo.
echo Installing optional vector search (large download, can take several minutes)...
pip install -r requirements-rag.txt
if errorlevel 1 (
  echo.
  echo Vector search packages did not install. The app will use keyword search. You can retry later with:
  echo   pip install -r requirements-rag.txt
) else (
  python tools\warm_models.py
)
echo.
echo Setup complete. Run run_app.bat to start the app, or "pytest" to run the tests.
pause
