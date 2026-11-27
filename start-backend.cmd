@echo off
REM LUDATAM - Backend local del agente conversacional (FASE 3)
REM Sin clave API arranca igualmente: el chat queda DESHABILITADO con aviso honesto.
REM Escucha solo en 127.0.0.1:8500. Cerrá esta ventana (Ctrl+C) para detenerlo.

cd /d "%~dp0"
"C:\Users\Juan\AppData\Local\Programs\Python\Python313\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8500
pause
