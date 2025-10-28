@echo off
echo ========================================
echo Activity Tracker - Frontend Setup
echo ========================================
echo.

echo Installing Python dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo To run the application:
echo   python app.py
echo.
pause
