@echo off
echo ============================================================
echo   ACTUALIZANDO LATEX CON DATOS REALES
echo ============================================================
echo.

echo Copiando metricas al documento LaTeX...
docker-compose exec storage-consumer python scripts/update_latex_data.py

echo.
echo ============================================================
echo LaTeX actualizado con datos reales del sistema
echo ============================================================
echo.
echo Ahora puedes compilar el PDF con: scripts\compile_latex.bat
echo.
pause
