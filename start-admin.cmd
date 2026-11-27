@echo off
cd /d "%~dp0"
REM LUDATAM - Arranque unificado con gestion de procesos.
REM Un unico proceso por servicio, sin duplicados ni huerfanos.
python scripts\process_manager.py run
pause