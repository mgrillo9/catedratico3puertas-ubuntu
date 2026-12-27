@echo off
rem Abre un programa de la suite en la terminal, para usar sus opciones. Ejemplos:
rem   consola.cmd chau-patente --auto --rendimiento "Máximo esfuerzo" C:\Fotos
rem   consola.cmd filtrando-la-voiture --listar C:\Fotos --esfuerzo Máximo
rem   consola.cmd chau-patente --help
chcp 65001 >nul
"%~dp0runtime\bin\python.exe" "%~dp0app\winstart.py" %*
