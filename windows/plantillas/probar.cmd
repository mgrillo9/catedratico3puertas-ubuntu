@echo off
rem Revisa que todo funcione. Para comprobar también el HEIC:  probar.cmd C:\ruta\foto.heic
chcp 65001 >nul
"%~dp0runtime\bin\python.exe" "%~dp0app\winstart.py" --probar %*
echo.
pause
